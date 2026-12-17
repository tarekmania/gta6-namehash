#!/usr/bin/env python3
"""gta6-namehash — resolve GTA 6 (RAGE 9) joaat hashes to names.

Three tiers of answer:

  * confirmed — a GTA 6 reverse-engineering project (the format notes, SixNG)
    has assigned this name to this hash while working with the real data.
  * exe — a name SixNG matched against a member, struct or enum hash of the
    game executable's parser table (names_exe.txt). A hash match found by
    searching, about 1 % chance matches, so kept apart from confirmed.
  * candidate — a public GTA V name whose joaat equals the hash. Very likely
    the real name, but a hash match alone, so verify it in context.

Subcommands:

  build            Harvest identifiers from public GTA V / RDR name sources and
                   write the candidate dictionary (both case-sensitive and
                   lower-case joaat). No game files.
  build-confirmed  Scan GTA 6 RE repos for hash<->name pairs they assert, and
                   write the confirmed dictionary. Re-run as those repos grow.
  build-exe        Read SixNG's names_exe.txt and write the exe layer.
  resolve          Take hashes (args, files, or stdin) and print each one's
                   name and tier.
  guess            Try GTA-style names built from known words against the
                   hashes no list names yet, with a random-hash control run
                   that shows how many hits chance alone gives.

Stdlib only. Python 3.8+.
"""
import argparse, json, os, random, re, sys, glob
from collections import Counter
from joaat import joaat_exact, joaat_feed, joaat_finish

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_:]{2,80}")
HEX8 = re.compile(r"(?<![0-9a-fx])([0-9a-f]{8})(?![0-9a-f])", re.I)
HEXU = re.compile(r"0x([0-9a-f]{4})_?([0-9a-f]{4})\b", re.I)
SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".dds", ".bin", ".ytd", ".ydr",
            ".zip", ".7z", ".exe", ".dll", ".pdb", ".wav", ".ogg", ".mp3"}


def iter_text(paths, max_bytes=60_000_000):
    for _, text in iter_files(paths, max_bytes):
        yield text


def iter_files(paths, max_bytes=60_000_000):
    for root in paths:
        files = [root] if os.path.isfile(root) else glob.glob(root + "/**/*", recursive=True)
        for f in files:
            if not os.path.isfile(f) or "/.git/" in f:
                continue
            if os.path.splitext(f)[1].lower() in SKIP_EXT:
                continue
            try:
                if os.path.getsize(f) > max_bytes:
                    continue
                with open(f, errors="ignore") as fh:
                    yield f, fh.read()
            except OSError:
                continue


def extract_hashes(text):
    out = [int(m.group(1), 16) for m in HEX8.finditer(text)]
    out += [int(m.group(1) + m.group(2), 16) for m in HEXU.finditer(text)]
    return out


def cmd_build(args):
    names = set()
    for text in iter_text(args.source):
        names.update(IDENT.findall(text))
    table = {}
    for n in names:
        for h in (joaat_exact(n), joaat_exact(n.lower())):
            table.setdefault(f"{h:08x}", set()).add(n)
    out = {h: sorted(v) for h, v in sorted(table.items())}
    with open(args.out, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"{len(names):,} names -> {len(out):,} distinct hashes ({os.path.getsize(args.out)//1024:,} KiB)")


def enum_value_names(text):
    """SixNG's enum_values.txt: `<enum hash> <value> <name>` lines, each name
    listed only because its case-sensitive joaat is the value's hash in the
    game data."""
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3 and not line.startswith("#") and HEX8.fullmatch(parts[0]):
            yield parts[2]


def cmd_build_confirmed(args):
    """A confirmed pair is a name AND a hash that equals its joaat, both present
    in the same file of a GTA 6 RE repo — i.e. the repo assigned that name —
    or a name in SixNG's list of enum value names. Pairs already in the output
    file stay (a repo moving a name to another file does not unconfirm it),
    unless --fresh."""
    conf = {}
    if not args.fresh and os.path.exists(args.out):
        for h, names in load_dict(args.out).items():
            conf[h] = set(names)
    before = {h: set(v) for h, v in conf.items()}
    for path, text in iter_files(args.source):
        if os.path.basename(path) == "enum_values.txt":
            for n in enum_value_names(text):
                conf.setdefault(f"{joaat_exact(n):08x}", set()).add(n)
            continue
        written = set(extract_hashes(text))
        if not written:
            continue
        for n in set(IDENT.findall(text)):
            for h in (joaat_exact(n), joaat_exact(n.lower())):
                if h in written:
                    conf.setdefault(f"{h:08x}", set()).add(n)
    out = {h: sorted(v) for h, v in sorted(conf.items())}
    with open(args.out, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    new = sum(1 for h in out if h not in before)
    print(f"{len(out):,} confirmed hash->name pairs -> {args.out} ({new:,} new, {len(before):,} kept)")


def exe_names(text):
    """SixNG's names_exe.txt: one name per line, `#` comment lines."""
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line


def cmd_build_exe(args):
    """Each name in names_exe.txt under its case-sensitive joaat, the form
    SixNG matched against the executable's parser table."""
    table = {}
    for path in args.source:
        with open(path, errors="ignore") as f:
            for n in exe_names(f.read()):
                table.setdefault(f"{joaat_exact(n):08x}", set()).add(n)
    out = {h: sorted(v) for h, v in sorted(table.items())}
    with open(args.out, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    conf = load_dict(args.confirmed) if os.path.exists(args.confirmed) else {}
    new = sum(1 for h in out if h not in conf)
    print(f"{len(out):,} exe hash->name pairs -> {args.out} ({new:,} not in {args.confirmed})")


def load_dict(path):
    with open(path) as f:
        return json.load(f)


def collect_hashes(args):
    """Hashes from the command line, -f files, or stdin, in order, without repeats."""
    hashes = []
    for a in args.hashes:
        a = a.strip().lower().replace("0x", "").replace("_", "")
        if re.fullmatch(r"[0-9a-f]{1,8}", a):
            hashes.append(int(a, 16))
    if args.file:
        for p in args.file:
            with open(p, errors="ignore") as f:
                hashes += extract_hashes(f.read())
    if not sys.stdin.isatty() and not hashes and not args.file:
        hashes += extract_hashes(sys.stdin.read())
    seen, uniq = set(), []
    for h in hashes:
        if h not in seen:
            seen.add(h); uniq.append(h)
    return uniq


def cmd_resolve(args):
    cand = load_dict(args.dict)
    conf = load_dict(args.confirmed) if os.path.exists(args.confirmed) else {}
    exe = load_dict(args.exe) if os.path.exists(args.exe) else {}
    uniq = collect_hashes(args)
    n_conf = n_exe = n_cand = miss = 0
    for h in uniq:
        key = f"{h:08x}"
        if key in conf:
            n_conf += 1
            if not args.unresolved:
                print(f"{h:08x}\t{', '.join(conf[key])}\t[confirmed]")
        elif key in exe:
            n_exe += 1
            if not args.unresolved:
                print(f"{h:08x}\t{', '.join(exe[key])}\t[exe]")
        elif key in cand:
            n_cand += 1
            if not args.unresolved:
                print(f"{h:08x}\t{', '.join(cand[key])}\t[candidate]")
        else:
            miss += 1
            if args.unresolved or args.show_missing:
                print(f"{h:08x}\t?")
    sys.stderr.write(f"\n{n_conf} confirmed, {n_exe} exe, {n_cand} candidate, {miss} unresolved "
                     f"(of {len(uniq)})\n")
    if n_exe or n_cand:
        sys.stderr.write("exe and candidate names are joaat matches, not confirmed GTA 6 names — verify in context\n")


# --- guess -----------------------------------------------------------------

WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")

# How the words of a name are joined, as (first piece, next piece) builders.
STYLES = {
    "pascal": (str.capitalize, str.capitalize),            # PedModelInfo
    "camel": (str.lower, str.capitalize),                  # pedModelInfo
    "snake": (str.lower, lambda w: "_" + w),               # ped_model_info
    "lower": (str.lower, str.lower),                       # pedmodelinfo
    "upper": (str.upper, lambda w: "_" + w.upper()),       # PED_MODEL_INFO
}
DEFAULT_PREFIXES = ["", "C", "m_", "e"]


def vocabulary(name_lists, size):
    """The `size` most frequent words in the given names, lower-case, split at
    camelCase and underscores (CPedModelInfo -> c, ped, model, info)."""
    count = Counter()
    for names in name_lists:
        for n in names:
            for w in WORD.findall(n):
                if len(w) >= 2:
                    count[w.lower()] += 1
    return [w for w, _ in count.most_common(size)]


def guess_names(table, words, prefixes, styles, depth):
    """Join 1..depth distinct words in each style behind each prefix and look up
    the case-sensitive joaat of each name in `table` (hash -> label). Yields
    (hash, name, pattern) for every hit and returns the number of names tried.
    The joaat state is carried from piece to piece, so each name costs only
    its last word."""
    tried = 0

    def walk(state, name, used, first_fn, next_fn, pattern, left):
        nonlocal tried
        for w in words:
            if w in used:
                continue
            piece = (next_fn if used else first_fn)(w)
            st = joaat_feed(state, piece)
            h = joaat_finish(st)
            tried += 1
            if h in table:
                yield h, name + piece, pattern
            if left > 1:
                yield from walk(st, name + piece, used | {w}, first_fn, next_fn, pattern, left - 1)

    for pre in prefixes:
        base = joaat_feed(0, pre)
        for style in styles:
            first_fn, next_fn = STYLES[style]
            pattern = f"{pre or '-'}+{style}"
            yield from walk(base, pre, frozenset(), first_fn, next_fn, pattern, depth)
    return tried


def run_guess(targets, words, prefixes, styles, depth, control_factor=10, seed=0):
    """Search the targets and, in the same pass, control_factor x as many random
    hashes. Returns (target hits, control hit count, names tried)."""
    rng = random.Random(seed)
    table = {h: True for h in targets}
    while len(table) < len(targets) * (1 + control_factor):
        h = rng.getrandbits(32)
        table.setdefault(h, False)
    hits, seen, control = [], set(), set()
    gen = guess_names(table, words, prefixes, styles, depth)
    while True:
        try:
            h, name, pattern = next(gen)
        except StopIteration as stop:
            tried = stop.value
            break
        if table[h]:
            if (h, name) not in seen:
                seen.add((h, name)); hits.append((h, name, pattern))
        else:
            control.add(h)
    return hits, len(control), tried


def cmd_guess(args):
    hashes = collect_hashes(args)
    cand = load_dict(args.dict)
    conf = load_dict(args.confirmed) if os.path.exists(args.confirmed) else {}
    exe = load_dict(args.exe) if os.path.exists(args.exe) else {}
    if args.include_named:
        targets = hashes
    else:
        targets = [h for h in hashes
                   if f"{h:08x}" not in cand and f"{h:08x}" not in conf and f"{h:08x}" not in exe]
    if args.control < 1:
        sys.exit("--control must be at least 1: the random-hash run is what tells a hit from chance")
    if not targets:
        sys.exit("no unnamed hashes to guess (pass hashes, -f files or stdin; --include-named to keep named ones)")
    if args.words:
        with open(args.words, errors="ignore") as f:
            words = vocabulary([f.read().split()], args.vocab)
    else:
        words = vocabulary([[n for v in conf.values() for n in v],
                            [n for v in cand.values() for n in v]], args.vocab)
    styles = args.style or list(STYLES)
    prefixes = DEFAULT_PREFIXES if args.prefix is None else args.prefix
    hits, n_control, tried = run_guess(targets, words, prefixes, styles, args.depth,
                                       args.control, args.seed)
    for h, name, pattern in hits:
        print(f"{h:08x}\t{name}\t[guess]\t{pattern}")
    hit_hashes = len({h for h, _, _ in hits})
    chance = n_control / args.control
    expected = tried * len(targets) / 2**32
    sys.stderr.write(
        f"\n{tried:,} names tried ({len(words)} words, depth {args.depth}, "
        f"{len(prefixes)} prefixes, {len(styles)} styles) against {len(targets)} target hashes\n"
        f"{hit_hashes} hashes hit; the random-hash control hit {n_control} of "
        f"{len(targets) * args.control:,}, i.e. {chance:.1f} per {len(targets)} "
        f"(about {expected:.1f} expected by chance)\n"
        "guesses are candidates only: a hit near the control rate is noise, verify every name in context\n")


def main():
    p = argparse.ArgumentParser(prog="namehash", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="public name sources -> candidate dictionary")
    b.add_argument("source", nargs="+", help="public GTA V / RDR name dirs or files (no game files)")
    b.add_argument("-o", "--out", default="dictionary.json")
    b.set_defaults(func=cmd_build)

    c = sub.add_parser("build-confirmed", help="GTA 6 RE repos -> confirmed dictionary")
    c.add_argument("source", nargs="+", help="dirs of GTA 6 RE repos (format notes, SixNG, ...)")
    c.add_argument("-o", "--out", default="confirmed.json")
    c.add_argument("--fresh", action="store_true",
                   help="start from nothing instead of keeping the pairs already in the output file")
    c.set_defaults(func=cmd_build_confirmed)

    e = sub.add_parser("build-exe", help="SixNG's names_exe.txt -> exe layer")
    e.add_argument("source", nargs="+", help="names_exe.txt from SixNG (crates/sixng-core/src)")
    e.add_argument("-o", "--out", default="exe.json")
    e.add_argument("--confirmed", default="confirmed.json",
                   help="only to count how many pairs are new (never written)")
    e.set_defaults(func=cmd_build_exe)

    r = sub.add_parser("resolve", help="resolve hashes to names")
    r.add_argument("hashes", nargs="*", help="hashes as 8-hex or 0xAAAA_BBBB")
    r.add_argument("-d", "--dict", default="dictionary.json")
    r.add_argument("--confirmed", default="confirmed.json", help="confirmed dictionary (if present)")
    r.add_argument("--exe", default="exe.json", help="exe layer from SixNG's names_exe.txt (if present)")
    r.add_argument("-f", "--file", nargs="+", help="scan file(s) for hashes and resolve")
    r.add_argument("--unresolved", action="store_true", help="print only the hashes with no name")
    r.add_argument("--show-missing", action="store_true", help="also print unresolved as ?")
    r.set_defaults(func=cmd_resolve)

    g = sub.add_parser("guess", help="try GTA-style names against unnamed hashes, with a chance control")
    g.add_argument("hashes", nargs="*", help="hashes as 8-hex or 0xAAAA_BBBB")
    g.add_argument("-f", "--file", nargs="+", help="scan file(s) for hashes to guess")
    g.add_argument("-d", "--dict", default="dictionary.json")
    g.add_argument("--confirmed", default="confirmed.json")
    g.add_argument("--exe", default="exe.json")
    g.add_argument("--include-named", action="store_true",
                   help="also guess hashes the dictionaries already name (a recall check)")
    g.add_argument("-w", "--words", help="word list file (default: words of the names in both dictionaries)")
    g.add_argument("--vocab", type=int, default=300, help="most frequent words to use (default 300)")
    g.add_argument("--depth", type=int, default=2, help="words per name, at most (default 2)")
    g.add_argument("--prefix", nargs="*", help="name prefixes (default: none, C, m_, e)")
    g.add_argument("--style", nargs="+", choices=list(STYLES), help="joining styles (default: all)")
    g.add_argument("--control", type=int, default=10,
                   help="random control hashes per target hash (default 10)")
    g.add_argument("--seed", type=int, default=0, help="seed of the random control hashes")
    g.set_defaults(func=cmd_guess)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
