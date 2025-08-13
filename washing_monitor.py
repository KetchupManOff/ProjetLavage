import argparse
import time
import logging
import random
import json
from dataclasses import dataclass
from typing import Optional
import yaml
import requests
import paho.mqtt.client as mqtt

from emporia_client import EmporiaClient

try:
    from win10toast import ToastNotifier  # type: ignore
except Exception:  # pragma: no cover
    ToastNotifier = None

logger = logging.getLogger("washing_monitor")

@dataclass
class Settings:
    device_gid: int
    device_channel: int
    poll_interval_seconds: int
    idle_watt_threshold: float
    idle_stable_duration_seconds: int
    minimum_runtime_seconds: int
    notification_mode: str
    webhook_url: str
    toast_app_id: str
    log_level: str
    simulate: bool
    mqtt: dict


def load_config(path: str = 'config.yaml') -> Settings:
    with open(path, 'r', encoding='utf-8') as f:
        cfg = yaml.safe_load(f) or {}
    notif = cfg.get('notification', {})
    logging_cfg = cfg.get('logging', {})
    mqtt_cfg = cfg.get('mqtt', {})
    return Settings(
        device_gid=int(cfg.get('device_gid', 0)),
        device_channel=int(cfg.get('device_channel', 1)),
        poll_interval_seconds=int(cfg.get('poll_interval_seconds', 15)),
        idle_watt_threshold=float(cfg.get('idle_watt_threshold', 5)),
        idle_stable_duration_seconds=int(cfg.get('idle_stable_duration_seconds', 180)),
        minimum_runtime_seconds=int(cfg.get('minimum_runtime_seconds', 120)),
        notification_mode=str(notif.get('mode', 'print')).lower(),
        webhook_url=str(notif.get('webhook_url', '')),
        toast_app_id=str(notif.get('toast_app_id', 'ProjetLavage')),
        log_level=str(logging_cfg.get('level', 'INFO')).upper(),
        simulate=bool(cfg.get('simulate', False)),
        mqtt={
            'broker': str(mqtt_cfg.get('broker', '')),
            'port': int(mqtt_cfg.get('port', 1883)),
            'username': str(mqtt_cfg.get('username', '')),
            'password': str(mqtt_cfg.get('password', '')),
            'topic_prefix': str(mqtt_cfg.get('topic_prefix', '')),
        }
    )


def send_notification(settings: Settings, message: str, payload: Optional[dict] = None):
    mode = settings.notification_mode
    payload = payload or {}
    if mode == 'print':
        print(f"[NOTIF] {message} | {payload}")
    elif mode == 'toast':
        if ToastNotifier is None:
            logger.warning('win10toast non disponible, fallback print')
            print(f"[NOTIF] {message}")
        else:
            try:
                toaster = ToastNotifier()
                toaster.show_toast(settings.toast_app_id, message, duration=6, threaded=True)
            except Exception as e:
                logger.error(f"Erreur toast: {e}")
    elif mode == 'webhook':
        if not settings.webhook_url:
            logger.error('webhook_url non défini')
            return
        data = {"message": message, **payload}
        try:
            r = requests.post(settings.webhook_url, json=data, timeout=10)
            if r.status_code >= 300:
                logger.error(f"Webhook status {r.status_code}: {r.text[:200]}")
        except Exception as e:
            logger.error(f"Erreur webhook: {e}")
    else:
        logger.error(f"Mode notification inconnu: {mode}")


class MqttClient:
    def __init__(self, settings):
        self.client = mqtt.Client()
        self.settings = settings
        if settings.mqtt.get('username') and settings.mqtt.get('password'):
            self.client.username_pw_set(settings.mqtt['username'], settings.mqtt['password'])
        self.client.connect(settings.mqtt['broker'], settings.mqtt['port'])

    def publish(self, topic, payload):
        full_topic = f"{self.settings.mqtt['topic_prefix']}/{topic}"
        self.client.publish(full_topic, payload)


def simulate_watts(t: float) -> float:
    # Courbe fictive: montée 0->500W (1 min), plateau 500-550W +- bruit (10 min), chute progressive, idle ~2W
    cycle_total = 15 * 60  # 15 min total
    if t > cycle_total:
        return random.uniform(1.5, 2.5)
    if t < 60:
        return (t / 60) * 500 + random.uniform(-10, 10)
    if t < 11 * 60:
        return 520 + random.uniform(-30, 30)
    # chute
    remaining = 15 * 60 - t
    return max(2, (remaining / (4 * 60)) * 520 + random.uniform(-15, 15))


def monitor(settings: Settings, once: bool = False):
    logging.getLogger().setLevel(settings.log_level)
    client: Optional[EmporiaClient] = None
    mqtt_client: Optional[MqttClient] = None
    if not settings.simulate:
        client = EmporiaClient()
    if settings.mqtt.get('broker'):
        mqtt_client = MqttClient(settings)

    start_time = time.time()
    last_above_time: Optional[float] = None
    finish_declared = False

    while True:
        loop_start = time.time()
        if settings.simulate:
            elapsed = loop_start - start_time
            watts = simulate_watts(elapsed)
        else:
            watts = client.read_instant_watts(settings.device_gid, settings.device_channel) if client else None

        if watts is None:
            logger.warning('Lecture watt = None')
        else:
            logger.debug(f"Puissance: {watts:.1f} W")
            if mqtt_client:
                mqtt_client.publish("puissance", json.dumps({"watts": watts}))

        now = time.time()
        if watts is not None and watts > settings.idle_watt_threshold:
            last_above_time = now
            if finish_declared:
                logger.info('Nouvelle activité détectée, réinitialisation de l\'état.')
                start_time = now
                finish_declared = False
        if not finish_declared and last_above_time is not None:
            time_since_above = now - last_above_time
            runtime = now - start_time
            if runtime >= settings.minimum_runtime_seconds and time_since_above >= settings.idle_stable_duration_seconds:
                finish_declared = True
                message = 'Cycle de lavage terminé'
                payload = {
                    'device_gid': settings.device_gid,
                    'energy_Wh': None,
                    'runtime_seconds': int(runtime),
                    'timestamp': int(now),
                }
                send_notification(settings, message, payload)
                logger.info(message)
                if mqtt_client:
                    mqtt_client.publish("cycle", json.dumps({"event": "cycle_finished", **payload}))
        if once:
            break
        elapsed_loop = time.time() - loop_start
        sleep_time = max(0.0, settings.poll_interval_seconds - elapsed_loop)
        time.sleep(sleep_time)


def parse_args():
    p = argparse.ArgumentParser(description='Surveillance machine à laver (Emporia)')
    p.add_argument('--config', default='config.yaml')
    p.add_argument('--once', action='store_true', help='Une seule lecture puis stop')
    return p.parse_args()


if __name__ == '__main__':
    args = parse_args()
    settings = load_config(args.config)
    monitor(settings, once=args.once)
