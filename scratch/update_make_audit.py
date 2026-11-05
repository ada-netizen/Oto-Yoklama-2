with open("make_audit_data.js", "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("status: 'covered'", "status: 'candidate'")

with open("make_audit_data.js", "w", encoding="utf-8") as f:
    f.write(text)

print("make_audit_data.js updated")

