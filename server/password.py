"""Read the join password locally or from a provisioning pipe."""
import getpass
import os
import sys
from pathlib import Path
from werkzeug.security import generate_password_hash

password = getpass.getpass("New join password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n")
if not 16 <= len(password) <= 128:
    sys.exit("Use 16 to 128 characters.")
os.umask(0o077)
path = Path.home()/".config/magpie-join/password.hash"
tmp = path.with_suffix(".tmp")
tmp.write_text(generate_password_hash(password))
tmp.replace(path)
