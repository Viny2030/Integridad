import re
def strip_claude_attribution(message):
    lines = message.split(b"\n")
    filtrado = [l for l in lines if not re.match(rb"^(Co-Authored-By: Claude|Claude-Session:)", l)]
    while filtrado and filtrado[-1] == b"":
        filtrado.pop()
    return b"\n".join(filtrado)
