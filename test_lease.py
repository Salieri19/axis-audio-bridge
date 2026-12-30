from unittest.mock import patch
from types import SimpleNamespace
from lease import HELPER
import sys
def simulate(fail=False):
    calls=[]
    def command(args,**kw):
        calls.append(args)
        return SimpleNamespace(returncode=int(fail and len(calls)==2),stderr='',stdout='')
    with patch.object(sys,'argv',['helper','public','192.0.2.10','192.0.2.20']),patch('select.select',side_effect=[([],[],[])]*5+[([0],[],[])]),patch('subprocess.run',command):
        try: exec(HELPER,{})
        except RuntimeError: assert fail
    assert ['add' if '--timeout=120' in c else 'remove' for c in calls]==(['add','add','remove'] if fail else ['add','add','remove','add','remove','remove'])
    assert all('192.0.2.10/32' in c[2] and '192.0.2.20/32' in c[2] and '8095' in c[2] for c in calls)
simulate()
simulate(True)
print('lease OK')
