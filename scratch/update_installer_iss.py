with open("installer.iss", "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace('#define MyAppVersion "2.3.5"', '#define MyAppVersion "2.3.6"')

with open("installer.iss", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(text)

print("installer.iss updated to 2.3.6")

