import json
import os
import joblib
import numpy as np
import paho.mqtt.client as mqtt

# Silenciar mensagens verbosas do TensorFlow
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
import tensorflow as tf

# ==========================================
# CONFIGURAÇÕES E CARREGAMENTO DOS MODELOS
# ==========================================
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC = "smartspin/telemetry"

SEQUENCE_LENGTH = 10
telemetry_window = []

# Caminhos dos artefatos em ai_models/
KMEANS_PATH = os.path.join("ai_models", "kmeans_model.pkl")
SCALER_PATH = os.path.join("ai_models", "scaler.pkl")
LSTM_PATH = os.path.join("ai_models", "lstm_fatigue.keras")
QTABLE_PATH = os.path.join("ai_models", "q_table.npy")

kmeans_model = None
scaler_model = None
lstm_model = None
q_table = None

RL_ACTIONS = {
    0: "MANTER CARGA E RITMO",
    1: "REDUZIR CARGA EM 10%",
    2: "REDUZIR CARGA EM 15% nos próximos 60s",
    3: "AUMENTAR CARGA EM 5%",
}


def load_ai_artifacts():
  """Carrega os artefatos dos modelos treinados salvos em ai_models/."""
  global kmeans_model, scaler_model, lstm_model, q_table

  print("==================================================")
  print("[SmartSpin AI] Inicializando Backend & Modelos...")

  try:
    if os.path.exists(KMEANS_PATH) and os.path.exists(SCALER_PATH):
      kmeans_model = joblib.load(KMEANS_PATH)
      scaler_model = joblib.load(SCALER_PATH)
      print(" -> K-Means & Scaler: Carregados com sucesso.")

    if os.path.exists(LSTM_PATH):
      lstm_model = tf.keras.models.load_model(LSTM_PATH)
      print(" -> Rede Neural LSTM: Carregada com sucesso.")

    if os.path.exists(QTABLE_PATH):
      q_table = np.load(QTABLE_PATH)
      print(" -> Q-Table (Aprendizado por Reforço): Carregada com sucesso.")
  except Exception as e:
    print(f" -> Erro ao carregar modelos: {e}")

  print("==================================================")


# ==========================================
# PIPELINE DE INFERÊNCIA EM TEMPO REAL
# ==========================================
def process_inference(rpm: float, watts: float, bpm: float):
  global telemetry_window

  # 1. Perfilamento de Atleta (K-Means)
  if kmeans_model and scaler_model:
    features_scaled = scaler_model.transform([[rpm, watts, bpm]])
    cluster = int(kmeans_model.predict(features_scaled)[0])
    profile_names = {
        0: "Iniciante / Aquecimento",
        1: "Moderado / Aeróbico",
        2: "Intenso / Anaeróbico",
    }
    profile_desc = profile_names.get(cluster, f"Cluster #{cluster}")
  else:
    cluster = 0 if bpm < 140 else (1 if bpm < 175 else 2)
    profile_desc = [
        "Iniciante / Aquecimento",
        "Moderado / Aeróbico",
        "Intenso / Anaeróbico",
    ][cluster]

  # 2. Previsão de Fadiga (Rede Neural LSTM)
  telemetry_window.append([rpm, watts, bpm])
  if len(telemetry_window) > SEQUENCE_LENGTH:
    telemetry_window.pop(0)

  if lstm_model and len(telemetry_window) == SEQUENCE_LENGTH:
    input_seq = np.array([telemetry_window])
    fatigue_prob = float(lstm_model.predict(input_seq, verbose=0)[0][0])
  else:
    fatigue_prob = min(max((bpm - 130) / 70.0, 0.0), 1.0)

  fatigue_pct = fatigue_prob * 100

  # 3. Prescrição de Carga (Aprendizado por Reforço - Q-Learning)
  if q_table is not None:
    fatigue_state = int(np.digitize(fatigue_prob, bins=[0.3, 0.6, 0.85]))
    try:
      action_idx = int(np.argmax(q_table[cluster, fatigue_state]))
      recommendation = RL_ACTIONS.get(action_idx, "MANTER CARGA E RITMO")
    except Exception:
      recommendation = (
          "REDUZIR CARGA EM 15% nos próximos 60s"
          if fatigue_prob > 0.8
          else "MANTER CARGA E RITMO"
      )
  else:
    recommendation = (
        "REDUZIR CARGA EM 15% nos próximos 60s"
        if fatigue_prob > 0.85
        else "MANTER CARGA E RITMO"
    )

  # Log de Execução no Terminal
  print(
      f"\n[Telemetria Recebida] RPM: {rpm:<3.0f} | Watts: {watts:<3.0f} W |"
      f" BPM: {bpm:<3.0f}"
  )
  print(f" ├─ [K-Means]  Perfil: {profile_desc}")
  print(f" ├─ [LSTM]     Risco de Exaustão: {fatigue_pct:.1f}%")

  if fatigue_prob > 0.75:
    print(
        " 🚨 ALERTA PREDITIVO: Risco elevado de exaustão nos próximos 60s!"
    )

  print(f" └─ [RL Agent] Prescrição: {recommendation}")
  print("-" * 65)


# ==========================================
# SUBSCRIÇÃO MQTT
# ==========================================
def on_connect(client, userdata, flags, rc):
  if rc == 0:
    print(f"[MQTT] Conectado ao Broker HiveMQ com sucesso.")
    client.subscribe(MQTT_TOPIC)
    print(f"[MQTT] Inscrito no tópico: {MQTT_TOPIC}\nAguardando pacotes...")
  else:
    print(f"[MQTT] Falha na conexão. Código: {rc}")


def on_message(client, userdata, msg):
  try:
    payload = json.loads(msg.payload.decode("utf-8"))
    process_inference(
        float(payload.get("rpm", 0)),
        float(payload.get("watts", 0)),
        float(payload.get("bpm", 0)),
    )
  except Exception as e:
    print(f"[MQTT] Erro no processamento da mensagem: {e}")


def main():
  load_ai_artifacts()
  client = mqtt.Client(client_id="SmartSpin_Backend_Subscriber")
  client.on_connect = on_connect
  client.on_message = on_message

  try:
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.loop_forever()
  except KeyboardInterrupt:
    print("\n[Backend] Encerrando serviço...")
    client.disconnect()


if __name__ == "__main__":
  main()