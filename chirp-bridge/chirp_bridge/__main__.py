import os


def _drop_root() -> None:
    """Start as root only to make the data folder writable (Docker creates
    host folders as root), then run as nobody."""
    if os.name != "posix" or os.getuid() != 0 or os.environ.get("BRIDGE_RUN_AS_ROOT") == "1":
        return
    data = os.environ.get("BRIDGE_DATA", "/data")
    uid = gid = 65534
    try:
        os.makedirs(data, exist_ok=True)
        for root, dirs, files in os.walk(data):
            for n in [root] + [os.path.join(root, f) for f in files]:
                os.chown(n, uid, gid)
    except OSError:
        pass
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    os.environ["HOME"] = "/tmp"


_drop_root()
from .bridge import main  # noqa: E402

main()
