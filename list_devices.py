import logging
from emporia_client import EmporiaClient

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s %(name)s: %(message)s')


def main():
    client = EmporiaClient()
    devices = client.list_devices()
    for d in devices:
        print(f"GID={d.device_gid} | nom={d.device_name} | type={d.manufacturer} {d.model}")
        if d.channels:
            for ch in d.channels:
                print(f"  - channel {ch.channel_num}: name={ch.name} isActive={ch.is_active}")


if __name__ == '__main__':
    main()
