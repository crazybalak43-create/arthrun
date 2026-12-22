"""Unified offline engineering CLI. Legacy commands remain supported."""
import argparse
import importlib
import sys

COMMANDS = {
    'demo': 'demo', 'import-langfuse': 'langfuse',
    'reconcile': 'native_bridge', 'assess': 'native_tariff',
    'capture': 'attempt_capture', 'quality': 'langfuse_assurance',
    'bounds': 'bounded_cost', 'tariffs': 'tariff_gate',
    'trace-cost': 'trace_cost_assurance',
    'quickstart': 'quickstart', 'review': 'review',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=COMMANDS)
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        parser.parse_args()
    command = sys.argv[1]
    module = importlib.import_module('.'+COMMANDS[command], __package__)
    sys.argv = [sys.argv[0]+' '+command, *sys.argv[2:]]
    return module.main()


if __name__ == '__main__':
    raise SystemExit(main())
