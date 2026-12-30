"""Short, overlapping firewalld leases tied to the controller's stdin."""
import subprocess as sp

# Run only this self-contained code via isolated system Python. No user modules.
HELPER = r'''
import ipaddress, re, select, subprocess, sys
zone,source,target=sys.argv[1:]
if not re.fullmatch('[a-zA-Z0-9_-]+',zone): sys.exit(2)
source=ipaddress.IPv4Address(source)
target=ipaddress.IPv4Address(target)
def change(action,priority):
    rule=f'rule priority="{priority}" family="ipv4" source address="{source}/32" destination address="{target}/32" port port="8095" protocol="tcp" accept'
    args=['/usr/bin/firewall-cmd','--zone='+zone,'--'+action+'-rich-rule='+rule]
    if action=='add': args.append('--timeout=120')
    p=subprocess.run(args,capture_output=True,text=True,timeout=12,env={'PATH':'/usr/bin:/usr/sbin','LC_ALL':'C'})
    if p.returncode or 'ALREADY_ENABLED' in p.stderr:
        raise RuntimeError(p.stderr or p.stdout)
active=set()
priority=-11
try:
    while not select.select([0],[],[],0)[0]:
        change('add',priority)
        active.add(priority)
        for previous in active-{priority}:
            change('remove',previous)
            active.remove(previous)
        print('READY',flush=True)
        priority=-23-priority
        if select.select([0],[],[],45)[0]: break
finally:
    for previous in active:
        try: change('remove',previous)
        except Exception: pass
'''

class Lease:
    def __init__(self):
        self.process=None
        self.closed=False

    def close(self):
        self.closed=True
        p=self.process
        if p:
            p.stdin.close()
            try: p.wait(timeout=3)
            except sp.TimeoutExpired: pass

    def run(self,zone,source,target,report):
        if self.closed: return
        p=sp.Popen(['/usr/bin/pkexec','/usr/bin/python3','-I','-S','-c',HELPER,zone,source,target],
                   stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,cwd='/')
        self.process=p
        if self.closed: p.stdin.close()
        detail=''
        for line in p.stdout:
            if line.strip()=='READY':
                report(f'TCP 8095 je povolený pre {source} počas prehrávania.')
            else: detail=line.strip()[:160]
        p.wait()
        p.stdin.close()
        if not self.closed:
            raise RuntimeError('Výnimka nie je aktívna. '+detail)
