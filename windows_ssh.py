"""
ssh_manager_safe.py

Safe SSH manager for Windows (Paramiko-based).
- Works on Windows and UNIX.
- Removes any DDOS/botnet functionality.
- Does NOT save passwords by default (optionally you can choose to save at your own risk).
- Use only on systems you own or have explicit permission to manage.
"""

import os
import sys
import json
import socket
import getpass
import time
from typing import Optional, List, Dict

from colorama import Fore, init
import paramiko

init(autoreset=True)

HOSTS_FILE = "hosts.json"
DEFAULT_TIMEOUT = 10.0

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def display_menu():
    print(Fore.GREEN + "1. List Hosts")
    print(Fore.GREEN + "2. Run Command (all hosts)")
    print(Fore.GREEN + "3. Interactive Shell (per host)")
    print(Fore.GREEN + "4. Add Host")
    print(Fore.GREEN + "5. Check Host Reachability")
    print(Fore.GREEN + "6. Save Hosts to disk")
    print(Fore.RED   + "7. Exit")

# --- SSH helpers (paramiko) ---
def connect_ssh(host: str, port: int, username: str, password: Optional[str] = None,
                pkey_path: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT) -> paramiko.SSHClient:
    """
    Create and return a connected paramiko.SSHClient.
    Raises exceptions on failure (caller should handle them).
    """
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if pkey_path:
        pkey = paramiko.RSAKey.from_private_key_file(pkey_path)
        client.connect(hostname=host, port=port, username=username, pkey=pkey, timeout=timeout)
    else:
        client.connect(hostname=host, port=port, username=username, password=password, timeout=timeout)
    return client

def send_command(session: paramiko.SSHClient, command: str, timeout: float = DEFAULT_TIMEOUT) -> Dict[str, str]:
    """
    Run a command via exec_command and return stdout/stderr/exit_status.
    """
    stdin, stdout, stderr = session.exec_command(command, timeout=timeout)
    out = stdout.read().decode(errors="ignore")
    err = stderr.read().decode(errors="ignore")
    exit_code = stdout.channel.recv_exit_status()
    return {"stdout": out, "stderr": err, "exit_status": exit_code}

def interactive_shell(session: paramiko.SSHClient, prompt: bytes = b"$", timeout: float = DEFAULT_TIMEOUT) -> None:
    """
    Simple interactive-ish shell using invoke_shell; not a full terminal emulator,
    but useful for simple interactive commands (sudo, etc.)
    """
    chan = session.invoke_shell()
    chan.settimeout(1.0)
    print(Fore.CYAN + "[*] Opened interactive channel. Type 'exit' to return to menu.\n")
    try:
        # read any initial data
        time.sleep(0.2)
        while chan.recv_ready():
            print(chan.recv(4096).decode(errors="ignore"), end="")

        while True:
            cmd = input(">>> ")
            if cmd.strip().lower() == "exit":
                break
            chan.send(cmd + "\n")
            # read response (simple, not robust)
            time.sleep(0.2)
            out = b""
            start = time.time()
            while time.time() - start < timeout:
                try:
                    if chan.recv_ready():
                        out += chan.recv(4096)
                    else:
                        time.sleep(0.1)
                except Exception:
                    break
            if out:
                print(out.decode(errors="ignore"), end="")
    finally:
        chan.close()

# --- Host management ---
def load_hosts() -> List[Dict]:
    """
    Load hosts from HOSTS_FILE. Hosts will NOT contain saved passwords unless you chose to save them.
    """
    try:
        with open(HOSTS_FILE, "r") as f:
            data = json.load(f)
            if not isinstance(data, list):
                return []
            return data
    except FileNotFoundError:
        return []
    except Exception as e:
        print(Fore.RED + f"[!] Failed to load hosts: {e}")
        return []

def save_hosts(hosts: List[Dict]):
    """
    Save host list to disk. WARNING: do NOT save plaintext passwords unless you know the risk.
    This function will write whatever is passed in. We recommend storing only host/port/user.
    """
    with open(HOSTS_FILE, "w") as f:
        json.dump(hosts, f, indent=2)
    print(Fore.GREEN + f"[+] Hosts saved to {HOSTS_FILE}")

def add_host_interactive(hosts: List[Dict]):
    host = input("Enter host/IP: ").strip()
    port = input("Enter SSH port [22]: ").strip()
    port = int(port) if port else 22
    user = input("Enter username: ").strip()
    # Ask for password (do not store by default)
    password = getpass.getpass("Enter password (leave empty if you'll use keyfile or don't want to store): ")
    pkey = None
    if not password:
        pkey = input("Enter full path to private key file (or leave empty): ").strip() or None

    save_choice = input(Fore.YELLOW + "Save password to disk? (unsafe) [y/N]: ").strip().lower()
    store_password = save_choice == "y"

    host_entry = {"host": host, "port": port, "username": user}
    if store_password and password:
        host_entry["password"] = password
    if pkey:
        host_entry["pkey"] = pkey
    hosts.append(host_entry)
    print(Fore.GREEN + "[+] Host added (password saved: {})".format("yes" if store_password else "no"))

# --- Utility ---
def check_reachable(host: str, port: int, timeout: float = 3.0) -> bool:
    """
    Check TCP reachability for given port (non-invasive).
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False

# --- Main menu actions ---
def list_hosts(hosts: List[Dict]):
    if not hosts:
        print(Fore.RED + "No hosts configured.")
        return
    for i, h in enumerate(hosts, 1):
        print(Fore.CYAN + f"{i}. {h.get('host')}:{h.get('port')}  user={h.get('username')}  password_saved={'password' in h}")

def run_command_all(hosts: List[Dict]):
    if not hosts:
        print(Fore.RED + "No hosts available.")
        return
    cmd = input(Fore.GREEN + "Enter command to run on all hosts: ")
    for h in hosts:
        host = h["host"]
        port = int(h.get("port", 22))
        user = h["username"]
        password = h.get("password")  # may be absent
        pkey = h.get("pkey")
        if password is None:
            # prompt for password for this host if not saved
            password = getpass.getpass(f"Password for {user}@{host} (leave blank if using key): ")
            if password == "":
                password = None
        print(Fore.YELLOW + f"[{host}] connecting...")
        try:
            session = connect_ssh(host, port, user, password=password, pkey_path=pkey)
            res = send_command(session, cmd)
            print(Fore.GREEN + f"[{host}] STDOUT:\n{res['stdout']}")
            if res["stderr"]:
                print(Fore.RED + f"[{host}] STDERR:\n{res['stderr']}")
            print(Fore.CYAN + f"[{host}] Exit code: {res['exit_status']}")
            session.close()
        except Exception as e:
            print(Fore.RED + f"[{host}] Connection/command failed: {e}")

def interactive_per_host(hosts: List[Dict]):
    if not hosts:
        print(Fore.RED + "No hosts available.")
        return
    list_hosts(hosts)
    sel = input("Select host number to open interactive shell (or 'c' to cancel): ").strip()
    if sel.lower() == "c":
        return
    try:
        idx = int(sel) - 1
        h = hosts[idx]
    except Exception:
        print(Fore.RED + "Invalid selection.")
        return
    host = h["host"]
    port = int(h.get("port", 22))
    user = h["username"]
    password = h.get("password")
    pkey = h.get("pkey")
    if password is None and pkey is None:
        password = getpass.getpass(f"Password for {user}@{host} (leave blank to cancel): ")
        if not password:
            print(Fore.RED + "No credentials provided — aborting.")
            return
    try:
        session = connect_ssh(host, port, user, password=password, pkey_path=pkey)
        interactive_shell(session)
        session.close()
    except Exception as e:
        print(Fore.RED + f"Failed to open interactive shell: {e}")

def check_hosts_reachability(hosts: List[Dict]):
    if not hosts:
        print(Fore.RED + "No hosts configured.")
        return
    for h in hosts:
        host = h["host"]
        port = int(h.get("port", 22))
        ok = check_reachable(host, port)
        status = Fore.GREEN + "reachable" if ok else Fore.RED + "unreachable"
        print(Fore.CYAN + f"{host}:{port} -> {status}")

# --- Main program ---
def main():
    clear_screen()
    hosts = load_hosts()

    while True:
        print()
        display_menu()
        option = input(Fore.YELLOW + "Enter option: ").strip()
        if option == "1":
            list_hosts(hosts)
        elif option == "2":
            run_command_all(hosts)
        elif option == "3":
            interactive_per_host(hosts)
        elif option == "4":
            add_host_interactive(hosts)
        elif option == "5":
            check_hosts_reachability(hosts)
        elif option == "6":
            save_hosts(hosts)
        elif option == "7":
            save_before_exit = input(Fore.YELLOW + "Save hosts before exit? [Y/n]: ").strip().lower()
            if save_before_exit in ("", "y", "yes"):
                save_hosts(hosts)
            print(Fore.CYAN + "Exiting.")
            sys.exit(0)
        else:
            print(Fore.RED + "Invalid option.")

if __name__ == "__main__":
    main()
