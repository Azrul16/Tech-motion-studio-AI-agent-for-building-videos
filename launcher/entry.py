from launcher.service import main
import sys

if __name__ == '__main__':
    code = main()
    if code and sys.stdin.isatty():
        input('\nPress Enter to close this window...')
    raise SystemExit(code)
