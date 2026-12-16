#!/usr/bin/env python3
import os
import sys
import pprint
import datetime as dt
import sqlite3
import argparse
import subprocess

def adapt_datetime(DT):
    return DT.isoformat()

def convert_datetime(val):
    return dt.datetime.fromisoformat(val)

class CollectData():
  def __init__(self, DBname, system):
    self.DBname   = DBname
    self.system   = system
    sqlite3.register_adapter(dt.datetime, adapt_datetime)
    sqlite3.register_converter("DATETIME", convert_datetime)
    self.DB = sqlite3.connect(DBname)
    self.DB.row_factory = sqlite3.Row
    self.c = None
    self.initDB()
    
  def initDB(self):
    table = self.system
    self.c = self.DB.cursor()
    if True:
      dropU = 'DROP TABLE IF EXISTS usage;'
      self.c.execute(dropU)
      dropM = 'DROP TABLE IF EXISTS mounts;'
      self.c.execute(dropM)
    createU = \
      'CREATE TABLE IF NOT EXISTS usage( \n' +\
      ' timestamp      TIMESTAMP,        \n' +\
      ' system         TEXT,             \n' +\
      ' filesystem     TEXT,             \n' +\
      ' blocks         INTEGER,          \n' +\
      ' used           INTEGER,          \n' +\
      ' available      INTEGER,          \n' +\
      ' percent        INTEGER,          \n' +\
      ' PRIMARY KEY    (timestamp, system, filesystem) \n' +\
      ' );'
    print(createU)
    self.c.execute(createU)
    createM = \
      'CREATE TABLE IF NOT EXISTS mounts( \n' +\
      ' first      TIMESTAMP,   \n' +\
      ' last       TIMESTAMP,   \n' +\
      ' mount      TEXT         \n' +\
      ' system     TEXT         \n' +\
      ' );'
    print(createM)
    self.c.execute(createM)

  def UpdateDatabase(self, usage):
    #self.filename = filename
    suffixConvert = {'K' : 1024, 'M' : 1024**2, 'G' : 1024**3, 'T' : 1024**4}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    #fd = open(filename)
    for dev in usage:
        insert = \
          'INSERT OR REPLACE INTO usage             \n' \
          ' (timestamp, system, filesystem, blocks, \n' \
          ' used, available, percent )              \n' \
          ' VALUES(?, ?, ?, ?, ?, ?, ?);'
        values = [now, self.system, dev,
                  usage[dev]['blocks'],    usage[dev]['used'],
                  usage[dev]['available'], usage[dev]['pctUsed']]
        self.c.execute(insert, values)
        self.DB.commit()
    
        
  def getDF(self):
    skipFS = ' tmpfs devtmpfs overlay efivarfs none /tmp /run cgmfs /dev/shm udev'
    skipFS = skipFS.replace(' ', ' -x ').split()
    print(skipFS)
    sort   = ['sort', '-k', '1,1', ' -u', '-b']
    #cmd    = ['/bin/df'] + skipFS + ['|'] + sort
    cmd    = ['/bin/df'] + skipFS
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
    return lines

  def parseDF(self, data):
    mounts = {}
    usage  = {}
    for row in data:
      print(row)
      fs, blks, used, avail, pct, mount = row.split()
      print(fs, used, mount)
      if fs not in usage:
        usage[fs] = {'mounts' : []}
      usage[fs].update({'blocks' : blks, 'used' : used,
                        'available' : avail, 'pctUsed' : pct})
      usage[fs]['mounts'].append(mount)
    pprint.pprint(usage)
    return usage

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
  '''
  parser = argparse.ArgumentParser(description = 'global parms')
  parser.add_argument('-t', '--time', default=False, action='store_true', \
                      help='extract time from filename')
  parser.add_argument('system',  help='system du collected from')
  parser.add_argument('input',  help='input file name')
  args = parser.parse_args()
  print(args)
  '''

  system  = os.getenv('HOSTNAME')
  collect = CollectData('/home/jim/tools/df/df.sql', system)
  dfData  = collect.getDF()
  usage   = collect.parseDF(dfData)
  collect.UpdateDatabase(usage)

  
if __name__ == '__main__':
  # want unbuffered stdout for use with "tee"
  buffered = os.getenv('PYTHONUNBUFFERED')
  if buffered is None:
    myenv = os.environ.copy()
    myenv['PYTHONUNBUFFERED'] = 'Please'
    os.execve(sys.argv[0], sys.argv, myenv)
  main()

