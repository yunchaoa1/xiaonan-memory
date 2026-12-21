"""Restart the Hermes gateway after a weixin re-pair, then send a test message.

Usage: python weixin_restart_and_send.py <weixin:chat_id> "<message>" [delay_seconds]

Why detached: `hermes gateway restart` refuses while a chat turn is live
("Refusing to restart the gateway: 1 live session(s) would be interrupted").
Launch this script detached so it outlives the current turn: sleep past the
reply, restart, then send. Log -> D:/Hermes/cache/scratch/weixin_restart_and_send.log

Launch from the shell with:
  cd /d/Hermes/hermes-agent && python -c "
import subprocess, sys
DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
subprocess.Popen([sys.executable, r'D:/Hermes/skills/productivity/wecom-cli/scripts/weixin_restart_and_send.py',
                  'weixin:<chat_id>', 'message text'],
                 creationflags=DETACHED, stdin=subprocess.DEVNULL,
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)"
"""
import subprocess
import sys
import time

CLI = r'D:/Hermes/hermes-agent/hermes_cli/main.py'
CWD = r'D:/Hermes/hermes-agent'
LOG = r'D:/Hermes/cache/scratch/weixin_restart_and_send.log'


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    chat = sys.argv[1]
    msg = sys.argv[2]
    delay = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    log = open(LOG, 'a', encoding='utf-8')

    def run(args, timeout=240):
        log.write('\n$ ' + ' '.join(args) + '\n')
        log.flush()
        try:
            p = subprocess.run(args, cwd=CWD, capture_output=True, text=True,
                               timeout=timeout, encoding='utf-8', errors='replace')
            log.write((p.stdout or '') + (p.stderr or ''))
        except Exception as exc:  # noqa: BLE001
            log.write('EXC: %r\n' % (exc,))
        log.flush()

    time.sleep(delay)
    log.write('\n==== %s restart-and-send start ====\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
    log.flush()
    run([sys.executable, CLI, 'gateway', 'restart', '--yes'])
    time.sleep(4)
    run([sys.executable, CLI, 'gateway', 'status'])
    run([sys.executable, CLI, 'send', '--json', '--to', chat, msg])
    log.write('\n==== %s DONE ====\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
    log.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
