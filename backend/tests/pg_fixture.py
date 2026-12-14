"""Start only fresh, temporary PostgreSQL clusters bound to loopback."""
import os
import socket
import subprocess
import tempfile
from pathlib import Path


class IsolatedCluster:
    @classmethod
    def setUpClass(cls):
        binaries = Path(os.environ["SQLAGENT_TEST_PG_BIN"])
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        data = Path(cls.directory.name) / "db"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        subprocess.run([binaries / "initdb", "-D", data, "-A", "trust", "-U", "fixture", "--no-locale"],
                       check=True, stdout=subprocess.DEVNULL)
        control = [binaries / "pg_ctl", "-D", data, "-w"]
        subprocess.run([*control, "-l", data / "server.log", "-o",
                        f"-h 127.0.0.1 -p {cls.port}", "start"], check=True, stdout=subprocess.DEVNULL)
        cls.addClassCleanup(subprocess.run, [*control, "stop"], check=True, stdout=subprocess.DEVNULL)


async def provision_accounts(port):
    """Provision roles and a private database only in a new IsolatedCluster fixture."""
    import asyncpg
    admin = await asyncpg.connect(host="127.0.0.1",port=port,user="fixture",database="postgres")
    try:
        await admin.execute("CREATE ROLE fixture_reader LOGIN")
        await admin.execute("CREATE ROLE fixture_accounts LOGIN")
        await admin.execute("CREATE DATABASE fixture_accounts OWNER fixture_accounts")
        await admin.execute("REVOKE CONNECT ON DATABASE fixture_accounts FROM PUBLIC")
        await admin.execute("GRANT EXECUTE ON FUNCTION pg_control_system() TO fixture_reader")
        await admin.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO fixture_reader")
    finally:
        await admin.close()
    auth = await asyncpg.connect(host="127.0.0.1",port=port,user="fixture",database="fixture_accounts")
    try:
        await auth.execute("GRANT EXECUTE ON FUNCTION pg_control_system() TO fixture_accounts")
    finally:
        await auth.close()
