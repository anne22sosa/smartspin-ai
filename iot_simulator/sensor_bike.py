import json
import random
import time
import paho.mqtt.client as mqtt

# Configurações do Broker MQTT
BROKER = "broker.hivemq.com"
PORT = 1883
TOPIC = "smartspin/telemetry"

# Valores iniciais de simulação
rpm = 80
watts = 150
bpm = 130


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[MQTT] Conectado ao Broker {BROKER} com sucesso!")
    else:
        print(f"[MQTT] Falha na conexão. Código: {rc}")


def simulate_bike_telemetry():
    global rpm, watts, bpm

    client = mqtt.Client()
    client.on_connect = on_connect

    print(f"[IoT Simulator] Conectando ao broker {BROKER}...")
    client.connect(BROKER, PORT, 60)
    client.loop_start()

    print("[IoT Simulator] Simulador de bicicleta iniciado. Enviando dados...\n")

    try:
        while True:
            # Variação simulada dos sensores com ruído natural
            rpm = max(40, min(130, rpm + random.randint(-3, 3)))
            watts = max(80, min(400, watts + random.randint(-5, 8)))
            bpm = max(90, min(195, bpm + random.randint(-1, 2)))

            payload = {
                "timestamp": time.time(),
                "cadence_rpm": rpm,
                "power_watts": watts,
                "heart_rate_bpm": bpm,
            }

            # Envia o pacote JSON via MQTT
            message = json.dumps(payload)
            client.publish(TOPIC, message)

            print(
                f"[ENVIADO] RPM: {rpm} | Watts: {watts} W | BPM: {bpm} bpm -> Tópico: {TOPIC}"
            )
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[IoT Simulator] Simulação encerrada pelo usuário.")
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    simulate_bike_telemetry()