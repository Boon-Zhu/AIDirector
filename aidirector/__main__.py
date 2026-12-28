import importlib
import json
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = {
        'doctor': 'Check local dependencies and assets by stage (read-only)',
        'test': 'Run unit tests or select integration groups with --suite',
        'actor': 'Check actor shape keys and prepare the Blender scene',
        'speech': 'Synthesize local dialogue with GPT-SoVITS',
        'align': 'Align recorded speech to the 30 FPS timeline',
        'ldn': 'Validate notes, export visemes or generate motion',
        'perform': 'Prepare, freeze, replay or resume performances and pairs',
        'render': 'Render raw or adjusted motion with Blender',
        'diagnose': 'Inspect motion and preview selected frames',
        'pmx': 'Check PMX assets, render poses or replay a frame range',
        'validation': 'Audit sample splits and freeze single-factor comparisons',
        'experiment': 'Freeze, run and verify batch comparisons',
        'quality': 'Check decoded media, timing, sampling and suspect frames',
        'review': 'Export an anonymous paired review package',
        'player': 'Build an offline player for one to three experiment samples',
    }
    if argv and argv[0] in ('-h', '--help'):
        print('usage: python -m aidirector COMMAND [options]\n')
        for name, purpose in commands.items():
            print(f'  {name:12} {purpose}')
        print('\nUse COMMAND --help for details. See docs/README.md for guides.')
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
