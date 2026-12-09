import subprocess, sys, os

os.chdir(r'C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_modificabile')
env = dict(os.environ)
env['QT_QPA_PLATFORM'] = 'offscreen'

result = subprocess.run(
    [sys.executable, '-m', 'unittest', 
     'tests.test_algebra_tab.TestAlgebraTab.test_selezione_multipla_e_divisione'],
    capture_output=True, text=True, env=env, timeout=30
)

with open('test_result.txt', 'w', encoding='utf-8') as f:
    f.write('RC:' + str(result.returncode) + '\n')
    f.write('STDOUT:' + result.stdout + '\n')
    f.write('STDERR:' + result.stderr + '\n')

print('Done. RC:', result.returncode)
