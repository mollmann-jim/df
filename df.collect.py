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
  def __init__(self, DBname, system, drop):
    self.DBname         = DBname
    self.system         = system
    sqlite3.register_adapter(dt.datetime, adapt_datetime)
    sqlite3.register_converter("DATETIME", convert_datetime)
    self.DB             = sqlite3.connect(DBname)
    self.DB.row_factory = sqlite3.Row
    self.c              = None
    self.initDB(drop)
    self.macs           = ['mac', 'mac13', 'jaye', 'jayejim']
    
  def initDB(self, drop):
    table = self.system
    self.c = self.DB.cursor()
    print(drop)
    if drop:
      dropU = 'DROP TABLE IF EXISTS usage;'
      self.c.execute(dropU)
      dropM = 'DROP TABLE IF EXISTS mounts;'
      self.c.execute(dropM)
    createU = \
      'CREATE TABLE IF NOT EXISTS usage ( \n' +\
      ' timestamp      TIMESTAMP,         \n' +\
      ' system         TEXT,              \n' +\
      ' device         TEXT,              \n' +\
      ' blocks         INTEGER,           \n' +\
      ' used           INTEGER,           \n' +\
      ' available      INTEGER,           \n' +\
      ' percent        INTEGER,           \n' +\
      ' PRIMARY KEY    (timestamp, system, device) \n' +\
      ' );'
    #print(createU)
    self.c.execute(createU)
    createM = \
      'CREATE TABLE IF NOT EXISTS mounts ( \n' +\
      ' id         INTEGER PRIMARY KEY,    \n' +\
      ' first      TIMESTAMP,              \n' +\
      ' last       TIMESTAMP,              \n' +\
      ' device     TEXT,                   \n' +\
      ' mount      TEXT,                   \n' +\
      ' system     TEXT                    \n' +\
      ' );'
    #print(createM)
    self.c.execute(createM)

  def UpdateDatabase(self, usage):
    suffixConvert = {'K' : 1024, 'M' : 1024**2, 'G' : 1024**3, 'T' : 1024**4}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    for dev in usage:
        insert = \
          'INSERT OR REPLACE INTO usage             \n' \
          ' (timestamp, system, device, blocks,     \n' \
          ' used, available, percent )              \n' \
          ' VALUES(?, ?, ?, ?, ?, ?, ?);'
        values = [now, self.system, dev,
                  usage[dev]['blocks'],    usage[dev]['used'],
                  usage[dev]['available'], usage[dev]['pctUsed']]
        self.c.execute(insert, values)
        self.DB.commit()
        #print(dev, usage[dev]['mounts'])
        for mount in usage[dev]['mounts']:
          select = 'SELECT id, first, last FROM mounts      \n' \
            'WHERE device = ? AND mount = ? AND system = ?  \n' \
            'ORDER BY last DESC;'
          values = [dev, mount, self.system]
          self.c.execute(select, values)
          result = self.c.fetchone()
          if result is None:
            insupdt = 'INSERT INTO MOUNTS (          \n' \
              'first, last, device, mount, system ) \n' \
              'VALUES(?, ?, ?, ?, ?);'
            values = [now, now, dev, mount, self.system]
          else:
            rec = dict(result)
            insupdt = 'UPDATE MOUNTS SET last = ?  \n' \
              'WHERE id = ? ; '
            values = [now, rec['id']]
          self.c.execute(insupdt, values)
          self.DB.commit()
    
        
  def getDF(self, ssh):
    skipFS  = ' tmpfs devtmpfs overlay efivarfs none /tmp /run cgmfs /dev/shm udev'
    skipFS  = skipFS.replace(' ', ' -x ').split()
    macOpts = ['-lPk', '|', 'grep', '-v', '-e', 'Time']
    #print(skipFS)
    sort    = ['sort', '-k', '1,1', ' -u', '-b']
    #cmd    = ['/bin/df'] + skipFS + ['|'] + sort
    if self.system in self.macs:
      opts  = macOpts
    else:
      opts  = skipFS
    cmd     = ['/bin/df'] + opts
    if ssh:
      cmd  = ['ssh', self.system] + cmd
    CMD = ' '.join(cmd)
    #
    #
    #CMD += ' /mnt/*'
    #
    #
    print(CMD)
    result = doCmd(CMD)
    lines = []
    for line in result.stdout.decode('utf-8').splitlines():
      #print(line)
      if 'Filesystem' not in line:
        lines.append(line)
    #print(lines)
    return lines

  def parseDF(self, data):
    mounts = {}
    usage  = {}
    for row in data:
      print(row)
      fs, blks, used, avail, pct, mount = row.split(None, 5)
      #print(fs, used, mount)
      if fs not in usage:
        usage[fs] = {'mounts' : []}
      usage[fs].update({'blocks' : blks, 'used' : used,
                        'available' : avail, 'pctUsed' : pct})
      usage[fs]['mounts'].append(mount)
    #pprint.pprint(usage)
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
  parser = argparse.ArgumentParser(description = 'global parms')
  parser.add_argument('--drop', default=False, action='store_true', \
                      help='drop SQLite tables')
  parser.add_argument('system', nargs='?', help='system df collected from')
  args = parser.parse_args()
  print(args)
  
  if args.system is None:
    system = os.getenv('HOSTNAME')
    ssh    = False
  else:
    system = args.system
    ssh    = True
  collect = CollectData('/home/jim/tools/df/df.sql', system, args.drop)
  dfData  = collect.getDF(ssh)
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

