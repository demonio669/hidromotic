"""Constants for Hidromotic devices."""

DOMAIN = "hidromotic"

CONF_CONNECTION_TYPE = "connection_type"
CONNECTION_TYPE_LOCAL = "local"
CONNECTION_TYPE_CLOUD = "cloud"

# Time to wait for device metadata and configuration after WebSocket connection
INITIAL_DATA_WAIT_SECONDS = 10

# The CHI WebSocket client spaces commands by at least one second.
COMMAND_INTERVAL_SECONDS = 1

# Output types from device firmware (tipo & 0xF0)
OUTPUT_TYPE_MANGUERA = 0x10  # Hose
OUTPUT_TYPE_TANQUE = 0x20  # Tank
OUTPUT_TYPE_ZONA = 0x40  # Zone (flooding zone)
OUTPUT_TYPE_PISCINA = 0x50  # Pool
OUTPUT_TYPE_CICLON = 0x60  # Cyclon

# Output states (estado)
STATE_OFF = 0
STATE_ON = 1
STATE_PAUSED = 4
STATE_WAITING = 5
STATE_DISABLED = 7  # Disconnected/disabled

OUTPUT_STATE_NAMES = {
    STATE_OFF: "off",
    STATE_ON: "on",
    STATE_PAUSED: "paused",
    STATE_WAITING: "waiting",
    STATE_DISABLED: "disabled",
}

# Tank levels (nivel)
TANK_FULL = 0
TANK_EMPTY = 1
TANK_SENSOR_FAIL = 2
TANK_LEVEL_FAIL = 3
TANK_MEDIUM = 4

# Pump states
PUMP_OFF = 0
PUMP_ON = 1
PUMP_RECOVERY = 11
PUMP_NO_WATER = 5

# Pausa externa (pausa_externa)
PAUSA_EXTERNA_NINGUNA = 0
PAUSA_EXTERNA_ACTIVA = 1
PAUSA_EXTERNA_FALLA = 2
