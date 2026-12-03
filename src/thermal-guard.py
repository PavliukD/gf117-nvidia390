#!/usr/bin/python3
"""Factory-max fan request85C/82C hysteresis and secondary110C host shutdown.
Native95C/103C GPU work limiting is implemented in the private kernel module.
The existing104C emergency trip and all OEM/system protections remain intact.
"""
import argparse,errno,json,signal,subprocess,time
from pathlib import Path
CONTROL=Path('/sys/module/gf117_fan_telemetry/parameters/fan_boost')
CURVE=Path('/sys/module/gf117_fan_telemetry/parameters/curve_targets')
FACTORY='898,830,744,675,600,600,600,600'
FASTEST='600,600,600,600,600,600,600,600'
def decision(temperature,active):
 if temperature is None:return True,False
 if not isinstance(temperature,int) or not 0<=temperature<=127:raise ValueError('invalid current temperature')
 return (True if temperature>=85 else False if temperature<=82 else active),temperature>=110
def request(temperature,active,fan_write,poweroff):
 boost,shutdown=decision(temperature,active)
 if boost!=active:fan_write(boost)
 if shutdown:poweroff()
 return boost,shutdown
def selftest():
 for args,expected in [((84,False),(False,False)),((85,False),(True,False)),((83,True),(True,False)),((82,True),(False,False)),((109,False),(True,False)),((110,False),(True,True)),((None,False),(True,False))]:
  assert decision(*args)==expected
 actions=[];active=False
 for value in [80,85,84,82,110]:active,_=request(value,active,lambda b:actions.append(('fan',b)),lambda:actions.append(('poweroff',True)))
 assert actions==[('fan',True),('fan',False),('fan',True),('poweroff',True)]
 print(json.dumps({'passed':True,'hardware_actions_performed':False,'decisions_tested':7,'simulated_actions':actions}))
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
 if args.self_test:selftest();return
 stopping=False;poweroff_requested=False;last_error=None;last_notice=0
 def stop(*unused):
  nonlocal stopping
  stopping=True
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 def set_fan(active):
  CONTROL.write_text('1\n' if active else '0\n')
  if CONTROL.read_text().strip()!=str(int(active)):raise RuntimeError('fan mode readback mismatch')
  expected=FASTEST if active else FACTORY
  if CURVE.read_text().strip()!=expected:raise RuntimeError('fan target readback mismatch')
  print('Factory-max fan request '+str(active),flush=True)
 def poweroff():
  nonlocal poweroff_requested
  print('Current GPU temperature reached110C: requesting system poweroff; hardware104C protection retained.',flush=True)
  subprocess.run(['/usr/bin/systemctl','--no-block','poweroff'],check=True,timeout=5)
  poweroff_requested=True
 try:
  print('GF117 fan85C/release82C; native GPU95/103C; extra host-poweroff110C; existing emergency104C retained.',flush=True)
  while not stopping:
   value=None
   try:
    raw=subprocess.check_output(['/usr/local/bin/nvidia-smi','--query-gpu=temperature.gpu','--format=csv,noheader,nounits'],text=True,timeout=2).strip();value=int(raw)
    if not 0<=value<=127:raise ValueError('temperature out of sensor range')
    if last_error:print('Temperature telemetry recovered.',flush=True)
    last_error=None
   except (OSError,ValueError,subprocess.SubprocessError) as error:
    message=type(error).__name__
    if message!=last_error:print('Temperature telemetry unavailable ('+message+'); request factory-max fan, retain hardware protections.',flush=True)
    last_error=message
   try:
    active=CONTROL.read_text().strip()=='1'
    _,shutdown=request(value,active,set_fan,poweroff)
    if shutdown:return
   except OSError as error:
    if error.errno!=errno.EBUSY:raise
   if time.monotonic()-last_notice>=30:
    print('GPU temperature='+str(value)+'C; factory-max override='+CONTROL.read_text().strip(),flush=True);last_notice=time.monotonic()
   time.sleep(1)
 finally:
  if not poweroff_requested:
   try:set_fan(False)
   except OSError as error:print('Curve restore failed: '+type(error).__name__+'; kernel module retains its own restore path.',flush=True)
if __name__=='__main__':main()
