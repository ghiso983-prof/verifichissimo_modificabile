import subprocess
import sys

result = subprocess.run(
    [sys.executable, '-m', 'unittest', 'tests.test_algebra_tab', '-v'],
    capture_output=True, text=True,
    cwd=r'C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_modificabile'
)

print('=== STDOUT ===')
print(result.stdout)
print('=== STDERR ===')
print(result.stderr)
print('=== RETURN CODE ===')
print(result.returncode)

if result.returncode != 0:
    print('\nTESTS FAILED - Checking for sum-related errors...')
    # Look for ValueError about interi/frazioni
    if 'In modalità interi non si possono generare frazioni' in result.stdout:
        print('\n*** Found: Modalità interi error about fractions ***')
    if 'Valore conservato' in result.stdout or 'valore totale' in result.stdout.lower():
        print('\n*** Found: Total value preservation message ***')
    if 'Somma applicata' in result.stdout:
        print('\n*** Found: Somma applicata message ***')
