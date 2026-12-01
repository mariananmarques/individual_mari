"""
main.py
Projeto IoT SENAI - ESP32 MEDSTOCK (LED + BUZZER MH-FMD)


Atuadores:
1 LED       (GPIO 19)
1 Buzzer    (GPIO 18) - MH-F
MD, buzzer ativo acionado em nivel BAIXO
Arquitetura:
Site MedStock (Flask)
  -> HiveMQ Cloud (MQTT)
  -> ESP32 (este codigo)


O ESP32 RECEBE comandos pelo MQTT (topico de comandos) e
PUBLICA o estado do LED/buzzer (topico de status).
"""


import network
import time
import ujson


from machine import Pin
from umqtt.simple import MQTTClient




# =====================================================
# 1. IDENTIFICACAO DO ESP32 - nao mudar
# =====================================================


DEVICE_ID = "medstock"




# =====================================================
# 2. WIFI - nao mudar
# =====================================================


WIFI_SSID = "SENAI-IOT"
WIFI_PASSWORD = "12345678"




# =====================================================
# 3. MQTT - HIVEMQ CLOUD
# =====================================================


MQTT_BROKER = (
    "b1600c60a35c4520b32b9507d0b47b02"
    ".s1.eu.hivemq.cloud"
)


MQTT_PORT = 8883


MQTT_USER = "IOT-SENAI"
MQTT_PASSWORD = "12345678"


MQTT_CLIENT_ID = "esp32-sensores-01"


# Topico onde o ESP32 PUBLICA o estado
MQTT_TOPIC_STATUS = b"sensores/leitura"


# Topico onde o ESP32 RECEBE comandos
MQTT_TOPIC_COMANDOS = b"medstock/comandos"




# =====================================================
# 4. PINOS
# =====================================================


PIN_LED = 19
PIN_BUZZER = 18


# O MH-FMD liga com nivel BAIXO (0) e desliga com nivel ALTO (1).
# Se o seu modulo ligar com nivel ALTO, troque para False.
BUZZER_ATIVO_EM_BAIXO = True




# =====================================================
# 5. CONFIGURACAO DO LED E DO BUZZER
# =====================================================


led = Pin(PIN_LED, Pin.OUT)
buzzer = Pin(PIN_BUZZER, Pin.OUT)


led_ligado = False
buzzer_ligado = False


# Instante (ticks_ms) em que cada atuador deve desligar sozinho.
# None = sem desligamento automatico.
led_desliga_em = None
buzzer_desliga_em = None




def aplicar_led(ligar):


    global led_ligado


    led.value(1 if ligar else 0)


    led_ligado = ligar




def aplicar_buzzer(ligar):


    global buzzer_ligado


    if BUZZER_ATIVO_EM_BAIXO:
        buzzer.value(0 if ligar else 1)
    else:
        buzzer.value(1 if ligar else 0)


    buzzer_ligado = ligar




# Estado inicial: tudo desligado


aplicar_led(False)
aplicar_buzzer(False)




# =====================================================
# 6. CONECTAR AO WIFI
# =====================================================


def conectar_wifi():


    print()
    print("================================")
    print("CONECTANDO AO WIFI")
    print("================================")


    wifi = network.WLAN(network.STA_IF)


    wifi.active(True)


    if not wifi.isconnected():


        print("Conectando ao Wi-Fi...")


        wifi.connect(WIFI_SSID, WIFI_PASSWORD)


        contador = 0


        while not wifi.isconnected():


            print(".", end="")


            time.sleep(1)


            contador += 1


            if contador >= 30:


                print()
                print("ERRO: Wi-Fi nao conectou.")


                return False


    print()
    print("Wi-Fi conectado com sucesso!")


    configuracao = wifi.ifconfig()


    print("IP:     ", configuracao[0])
    print("Mascara:", configuracao[1])
    print("Gateway:", configuracao[2])
    print("DNS:    ", configuracao[3])


    return True




# =====================================================
# 7. PUBLICAR ESTADO
# =====================================================


def publicar(client, dados):


    try:


        mensagem = ujson.dumps(dados)


        print()
        print("Publicando MQTT:", mensagem)


        client.publish(MQTT_TOPIC_STATUS, mensagem)


        return True


    except Exception as erro:


        print()
        print("ERRO AO PUBLICAR MQTT:", erro)


        return False




def publicar_estado(client, atuador):


    if atuador == "led":


        dados = {
            "device_id": DEVICE_ID,
            "sensor": "LED",
            "estado": "ligado" if led_ligado else "desligado"
        }


    else:


        dados = {
            "device_id": DEVICE_ID,
            "sensor": "BUZZER",
            "estado": "ligado" if buzzer_ligado else "desligado"
        }


    publicar(client, dados)




# =====================================================
# 8. RECEBER COMANDOS (CALLBACK MQTT)
# =====================================================
#
# Formato esperado da mensagem (JSON):
#
# {"atuador": "led",    "acao": "ligar"}
# {"atuador": "led",    "acao": "desligar"}
# {"atuador": "led",    "acao": "alternar"}
# {"atuador": "buzzer", "acao": "ligar"}
# {"atuador": "buzzer", "acao": "desligar"}
# {"atuador": "buzzer", "acao": "bipar", "duracao_ms": 500}
#
# NOVO - LED + buzzer juntos, desligam sozinhos:
# {"atuador": "alerta", "acao": "sinal", "duracao_ms": 300}
#
# "device_id" e opcional; se vier e for diferente, ignora.


# Fila simples de atuadores alterados (para publicar fora do callback)
alterados = []




def ao_receber(topico, mensagem):


    global led_desliga_em
    global buzzer_desliga_em


    print()
    print("Comando recebido:", mensagem)


    try:


        comando = ujson.loads(mensagem)


        destino = comando.get("device_id")


        if destino is not None and destino != DEVICE_ID:


            print("Comando para outro dispositivo. Ignorado.")


            return


        atuador = comando.get("atuador")
        acao = comando.get("acao")


        # ---------------- LED ----------------


        if atuador == "led":


            if acao == "ligar":
                aplicar_led(True)


            elif acao == "desligar":
                aplicar_led(False)


            elif acao == "alternar":
                aplicar_led(not led_ligado)


            else:
                print("Acao invalida para LED.")
                return


            led_desliga_em = None


            alterados.append("led")


        # -------------- BUZZER ---------------


        elif atuador == "buzzer":


            if acao == "ligar":


                aplicar_buzzer(True)
                buzzer_desliga_em = None


            elif acao == "desligar":


                aplicar_buzzer(False)
                buzzer_desliga_em = None


            elif acao == "bipar":


                duracao = int(comando.get("duracao_ms", 500))


                aplicar_buzzer(True)


                buzzer_desliga_em = time.ticks_add(
                    time.ticks_ms(),
                    duracao
                )


            else:
                print("Acao invalida para buzzer.")
                return


            alterados.append("buzzer")


        # ----- ALERTA (LED + BUZZER JUNTOS) -----


        elif atuador == "alerta":


            if acao == "sinal":


                duracao = int(comando.get("duracao_ms", 300))


                fim = time.ticks_add(
                    time.ticks_ms(),
                    duracao
                )


                aplicar_led(True)
                aplicar_buzzer(True)


                led_desliga_em = fim
                buzzer_desliga_em = fim


                alterados.append("led")
                alterados.append("buzzer")


            else:
                print("Acao invalida para alerta.")
                return


        else:


            print("Atuador desconhecido:", atuador)


    except Exception as erro:


        print("Erro ao processar comando:", erro)




# =====================================================
# 9. CONECTAR AO MQTT
# =====================================================


def conectar_mqtt():


    print()
    print("================================")
    print("CONECTANDO AO MQTT")
    print("================================")


    print("Broker:", MQTT_BROKER)
    print("Porta:", MQTT_PORT)
    print("Usuario:", MQTT_USER)
    print("Client ID:", MQTT_CLIENT_ID)
    print("TLS: ATIVADO")


    try:


        client = MQTTClient(
            MQTT_CLIENT_ID,
            MQTT_BROKER,
            port=MQTT_PORT,
            user=MQTT_USER,
            password=MQTT_PASSWORD,
            keepalive=60,
            ssl=True,
            ssl_params={
                "server_hostname": MQTT_BROKER
            }
        )


        client.set_callback(ao_receber)


        client.connect()


        client.subscribe(MQTT_TOPIC_COMANDOS)


        print()
        print("MQTT CONECTADO COM SUCESSO!")
        print("Escutando:", MQTT_TOPIC_COMANDOS)


        return client


    except Exception as erro:


        print()
        print("ERRO NA CONEXAO MQTT")
        print("Tipo:", type(erro))
        print("Erro:", erro)


        return None




# =====================================================
# 10. INICIO DO SISTEMA
# =====================================================


print()
print("================================")
print("     SISTEMA IoT - SENAI")
print("================================")
print("ESP32 MEDSTOCK - LED + BUZZER")
print("LED:    GPIO", PIN_LED)
print("BUZZER: GPIO", PIN_BUZZER)
print("================================")




wifi_ok = conectar_wifi()


if not wifi_ok:


    print("Sistema interrompido. Motivo: falha no Wi-Fi.")


    raise SystemExit




client = conectar_mqtt()


if client is None:


    print("Sistema interrompido. Motivo: falha no MQTT.")


    raise SystemExit




# Publica o estado inicial


publicar_estado(client, "led")
publicar_estado(client, "buzzer")


print()
print("SISTEMA INICIALIZADO. Aguardando comandos...")




# =====================================================
# 11. LOOP PRINCIPAL
# =====================================================


ultimo_ping = time.ticks_ms()


while True:


    try:


        # -------------------------------------------
        # Verifica se chegou comando MQTT
        # -------------------------------------------


        client.check_msg()


        # -------------------------------------------
        # Publica o estado dos atuadores alterados
        # -------------------------------------------


        while alterados:


            publicar_estado(client, alterados.pop(0))


        # -------------------------------------------
        # Desligamento automatico do LED
        # -------------------------------------------


        if led_desliga_em is not None:


            if time.ticks_diff(
                time.ticks_ms(),
                led_desliga_em
            ) >= 0:


                aplicar_led(False)


                led_desliga_em = None


                publicar_estado(client, "led")


        # -------------------------------------------
        # Desligamento automatico do buzzer
        # -------------------------------------------


        if buzzer_desliga_em is not None:


            if time.ticks_diff(
                time.ticks_ms(),
                buzzer_desliga_em
            ) >= 0:


                aplicar_buzzer(False)


                buzzer_desliga_em = None


                publicar_estado(client, "buzzer")


        # -------------------------------------------
        # Mantem a conexao viva (ping a cada 30 s)
        # -------------------------------------------


        if time.ticks_diff(
            time.ticks_ms(),
            ultimo_ping
        ) >= 30000:


            client.ping()


            ultimo_ping = time.ticks_ms()


    except Exception as erro:


        # Conexao caiu: desliga por seguranca e reconecta


        print()
        print("Conexao perdida:", erro)


        aplicar_led(False)
        aplicar_buzzer(False)


        led_desliga_em = None
        buzzer_desliga_em = None


        time.sleep(3)


        if conectar_wifi():


            novo = conectar_mqtt()


            if novo is not None:


                client = novo


                ultimo_ping = time.ticks_ms()


    time.sleep_ms(50)