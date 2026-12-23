"""Create an editable invented evidence folder and review it offline."""
import argparse
from importlib.resources import files
from pathlib import Path
from .review import review_folder, render

NAMES = ('gateway.jsonl','observations.jsonl','contract.json')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('arthrun-starter'),
                        help='new directory; existing paths are never overwritten')
    args=parser.parse_args(argv)
    assets=files('token_guard').joinpath('starter')
    try:
        payloads={name:assets.joinpath(name).read_bytes() for name in NAMES}
        args.output.mkdir(parents=False,exist_ok=False)
        for name,data in payloads.items():
            (args.output/name).write_bytes(data)
        (args.output/'SYNTHETIC_EXAMPLE.txt').write_text(
            'Invented fixture, not customer evidence. Copy the directory and replace all three inputs with matched, independently reviewed records and remove this marker only after replacing all invented inputs. Before using for real work, see docs/expenditure-assurance.md.\n',encoding='utf-8')
    except OSError:
        print('Quickstart could not create a new evidence folder. Choose a new path with an existing parent.')
        return 2
    result=review_folder(args.output)
    print(render(result,example=True))
    print('Created evidence folder:',repr(str(args.output)))
    if result['status']!='conditional_fail':
        print('Unexpected starter assessment; do not use this fixture.')
        return 2
    print('Quickstart passed (the sample change was intentionally rejected).')
    print('Review a copied folder with arthrun review --folder PATH; add --json for the full assessment.')
    return 0
