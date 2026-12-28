import importlib
import json
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = ('ldn', 'actor', 'speech', 'align', 'render', 'perform', 'review', 'diagnose', 'experiment', 'test', 'doctor', 'pmx', 'quality', 'player', 'validation')
    if argv and argv[0] in ('-h', '--help'):
        print('usage: python -m aidirector {' + ','.join(commands) + '} ...\n\nCommands: ' + ', '.join(commands) + '. Use COMMAND --help for details.')
        return 0
    if not argv or argv[0] not in commands:
        print(json.dumps({'error': 'Expected command: ' + ', '.join(commands)}))
        return 2
    try:
        module = importlib.import_module('aidirector.' + argv.pop(0))
    except ModuleNotFoundError as exc:
        print(json.dumps({'error': str(exc)}))
        return 1
    return module.main(argv)


if __name__ == '__main__':
    sys.exit(main())
