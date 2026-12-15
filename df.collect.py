#!/usr/bin/env python3
import os
import sys
import pprint
import datetime as dt
import sqlite3
import argparse
import subprocess

class CollectData():
  def __init__(self, DBname, system):
    self.DBname   = DBname
    self.system   = system
    self.DB = sqlite3.connect(DBname)
    self.DB.row_factory = sqlite3.Row
    self.c = None
    self.initDB()
    
  def initDB(self):
    table = self.system
    self.c = self.DB.cursor()
    drop = 'DROP TABLE IF EXISTS ' + self.system + ';'
    self.c.execute(drop)
    create = \
      'CREATE TABLE IF NOT EXISTS ' + self.system + '( \n' +\
      ' timestamp      INTEGER DEFAULT CURRENT_TIMESTAMP, \n' +\
      ' directory      TEXT,    \n' +\
      ' rawSize        TEXT,    \n' +\
      ' size           INTEGER,  \n' +\
      ' PRIMARY KEY    (timestamp, directory) \n' +\
      ' );'
    #print(create)
    self.c.execute(create)

  def UpdateDatabase(self, filename, extractTime):
    self.filename = filename
    suffixConvert = {'K' : 1024, 'M' : 1024**2, 'G' : 1024**3, 'T' : 1024**4}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    fd = open(filename)
    for line in fd.readlines():
      (rawSize, directory) = line.rstrip('\n').split(maxsplit=1)
      if rawSize[0].isdigit():  # ignore error messages
        multiplier = rawSize[-1]
        size       = int(rawSize[:-1]) * suffixConvert[multiplier]
        insert = \
          'INSERT OR REPLACE INTO ' + self.system + ' \n' \
          '(timestamp, directory, rawSize, size) \n' \
          'VALUES(?, ?, ?, ?);'
        values = [now, directory, rawSize, size]
        self.c.execute(insert, values)
        self.DB.commit()
      else:
        print('MESSAGE:', line.rstrip('\n'))

        
  def getDF(self):
    skipFS = ' tmpfs devtmpfs overlay efivarfs none /tmp /run cgmfs /dev/shm udev'
    skipFS = skipFS.replace(' ', ' -x ').split()
    print(skipFS)
    sort   = ['sort', '-k', '1,1', ' -u', '-b']
    cmd    = ['/bin/df'] + skipFS + ['|'] + sort
    '''
    print(cmd)
    result = doCmd(cmd)
    for line in result.stdout.splitlines():
      print(line)
    '''
    CMD = ' '.join(cmd)
    print(CMD)
    result = doCmd(CMD)
    lines = []
    for line in result.stdout.decode('utf-8').splitlines():
      if 'Filesystem' not in line:
        lines.append(line)
    print(lines)
    return None



      
  def timeFromName(self, name):
    yyyymmdd = '-'.join(name.split('.')[-3].split('-')[0:3])
    hhmmss = name.split('-')[-1].replace('.', ':')
    now = dt.datetime.strptime(yyyymmdd + ' ' + hhmmss, '%Y-%m-%d %H:%M:%S')
    return now

def doCmd(command, printFailure = True, debug = False, input = None):
  if debug:
    print('doCmd:command:', command)
  result = subprocess.run(command, shell = True, stdout = subprocess.PIPE, \
                          stderr=subprocess.PIPE, input = input, check = False)
  if debug:
    if result.stdout is not None:
      print('stdout:' + '\n' + result.stdout.decode('utf-8'))
    if result.stderr is not None:
      print('stderr:' + '\n' + result.stderr.decode('utf-8'))

  if result.returncode != 0 & printFailure:
    #print(result.stdout)
    print('Failed: RC:', result.returncode, command)
    print(result.stderr)
  if debug:
    print('doCmd:result:', result)
  return result


def main():
  pp = pprint.PrettyPrinter(indent=4, sort_dicts=False)
  parser = argparse.ArgumentParser(description = 'global parms')
  parser.add_argument('-t', '--time', default=False, action='store_true', \
                      help='extract time from filename')
  parser.add_argument('system',  help='system du collected from')
  parser.add_argument('input',  help='input file name')
  args = parser.parse_args()
  print(args)

  collect = CollectData('/home/jim/tools/df/df.sql', args.system)
  dfData  = collect.getDF()
  return
  collect.UpdateDatabase(args.input, args.time)

  
if __name__ == '__main__':
  # want unbuffered stdout for use with "tee"
  buffered = os.getenv('PYTHONUNBUFFERED')
  if buffered is None:
    myenv = os.environ.copy()
    myenv['PYTHONUNBUFFERED'] = 'Please'
    os.execve(sys.argv[0], sys.argv, myenv)
  main()

