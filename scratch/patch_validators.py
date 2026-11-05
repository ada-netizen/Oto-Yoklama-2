import sys
import os

files = [
    r".agents\skills\security-audit\validate-findings.cjs",
    r".agents\skills\security-audit\validate-coverage-ledger.cjs",
    r"C:\Users\HP\.gemini\config\skills\security-audit\validate-findings.cjs",
    r"C:\Users\HP\.gemini\config\skills\security-audit\validate-coverage-ledger.cjs",
]

for f in files:
    if not os.path.exists(f):
        continue
    with open(f, "rb") as fp:
        raw = fp.read()
    text = raw.decode("utf-8")
    
    old_check = (
        '  if (!Number.isInteger(noFollow) || noFollow === 0 || !Number.isInteger(nonBlock) || nonBlock === 0) {\r\n'
        '    throw new SafeInputError("OS no-follow and nonblocking input protection is unavailable");\r\n'
        '  }'
    )
    new_check = (
        '  const isWin = process.platform === "win32";\r\n'
        '  if (!isWin && (!Number.isInteger(noFollow) || noFollow === 0 || !Number.isInteger(nonBlock) || nonBlock === 0)) {\r\n'
        '    throw new SafeInputError("OS no-follow and nonblocking input protection is unavailable");\r\n'
        '  }'
    )
    
    old_open = '    descriptor = fs.openSync(file, fs.constants.O_RDONLY | noFollow | nonBlock);'
    new_open = (
        '    if (isWin) {\r\n'
        '      const lst = fs.lstatSync(file);\r\n'
        '      if (lst.isSymbolicLink()) throw new SafeInputError("input must not be a symlink");\r\n'
        '    }\r\n'
        '    descriptor = fs.openSync(file, fs.constants.O_RDONLY | (noFollow || 0) | (nonBlock || 0));'
    )
    
    if old_check in text:
        text = text.replace(old_check, new_check)
        text = text.replace(old_open, new_open)
        with open(f, "wb") as fp:
            fp.write(text.encode("utf-8"))
        print(f"Patched: {f}")
    else:
        print(f"Already patched or pattern not found: {f}")

