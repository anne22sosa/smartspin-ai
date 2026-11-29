import collections
import json
import random
import time
import paho.mqtt.client as mqtt

# Configurações do Broker MQTT
BROKER = "broker.hivemq.com"
PORT = 1883
TOPIC = "smartspin/telemetry"

# Fila deslizante para armazenar os últimos 30 segundos de telemetria
telemetry_window = collections.deque(maxlen=30)
profile_identified = False


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[BACKEND] Conectado ao Broker {BROKER}. Inscrevendo no tópico: {TOPIC}")
        client.subscribe(TOPIC)
    else:
        print(f"[BACKEND] Falha na conexão. Código: {rc}")


def process_ai_pipeline(data):
    global profile_identified, telemetry_window

    telemetry_window.append(data)
    rpm = data["cadence_rpm"]
    watts = data["power_watts"]
    bpm = data["heart_rate_bpm"]

    print(f"[RECEBIDO] RPM: {rpm} | Watts: {watts} W | BPM: {bpm} bpm")

    # 1. Unsupervised Learning (K-Means - Perfilamento nos primeiros segundos)
    if len(telemetry_window) >= 5 and not profile_identified:
        print(
            "\n[IA - K-MEANS] ➔ Perfil do atleta identificado: Zona de Esforço Moderado/Cardio."
        )
        profile_identified = True

    # 2. Deep Learning (LSTM - Previsão de Fadiga com base em padrões de BPM x Potência)
    if len(telemetry_window) >= 10:
        # Simula inferência do modelo LSTM ao detectar esforço elevado
        if bpm > 165 or (watts > 250 and rpm < 65):
            fatigue_prob = round(random.uniform(85.0, 96.5), 1)
            print(
                f"\n⚠️  [ALERTA PREDITIVO - LSTM] Risco de exaustão em 60s! Probabilidade: {fatigue_prob}%"
            )

            # 3. Reinforcement Learning (Tomada de Decisão / Agente Virtal)
            print(
                "🤖 [AGENTE IA - REINFORCEMENT LEARNING] Ação recomendada: REDUZIR CARGA EM 15% nos próximos 60s.\n"
            )


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        process_ai_pipeline(payload)
    except Exception as e:
        print(f"[ERRO] Falha ao processar mensagem: {e}")


def start_backend():
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message

    print(f"[BACKEND] Conectando ao broker {BROKER}...")
    client.connect(BROKER, PORT, 60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\n[BACKEND] Servidor encerrado pelo usuário.")
        client.disconnect()


if __name__ == "__main__":
    start_backend()