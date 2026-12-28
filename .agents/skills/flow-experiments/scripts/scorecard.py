"""Create a blank, paired CSV scorecard for one platform and audience."""
import argparse
import csv
from io import StringIO
from pathlib import Path


def write_card(file, formats, hooks, paired):
    if not 1 <= paired <= hooks:
        raise ValueError("Paired hooks must be between 1 and the total hooks per format")
    if not formats or len(set(formats)) != len(formats) or any(
        not name or not name[0].isalnum() or not name.isprintable() for name in formats
    ):
        raise ValueError("Use distinct, printable format names starting with a letter or number")
    out = csv.writer(file)
    out.writerow(["Edit", "Pair", "Model", "Format", "Hook", "Impressions", "Starts",
                  "3s views", "Completed", "Clicks", "Spend", "Qualified leads",
                  "3s per impression", "Completion per start", "CTR", "Cost per qualified lead"])
    row = 1
    for index, name in enumerate(formats, 1):
        for hook in range(1, hooks + 1):
            key = f"{index}-{hook}"
            for model in (["Veo", "Omni"] if hook <= paired else ["Veo"]):
                row += 1
                out.writerow([model[0] + key, key if hook <= paired else "", model, name, hook,
                              *[""] * 7, *[f'=IF(COUNT({a}{row},{b}{row})<2,"",IF({b}{row}>0,{a}{row}/{b}{row},""))'
                                           for a, b in ("HF", "IG", "JF", "KL")]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--formats", nargs="+", required=True)
    parser.add_argument("--hooks", type=int, required=True, help="Veo hooks per format")
    parser.add_argument("--paired", type=int, required=True, help="Hooks also rendered with Omni per format")
    args = parser.parse_args()
    content = StringIO()
    write_card(content, args.formats, args.hooks, args.paired)
    with args.output.open("x", newline="", encoding="utf-8-sig") as file:
        file.write(content.getvalue())
