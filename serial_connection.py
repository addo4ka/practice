import serial

PORT = "COM4"
BAUDRATE = 9600
COMMANDS = {"A", "M", "O", "C", "S", "Q"}


def parse_message(line):
    parts = line.split(";")
    if parts == ["READY", "RAILWAY", "1"]:
        return "ready", None
    if len(parts) == 2 and parts[0] in ("OK", "ERR"):
        return parts[0].lower(), parts[1]
    if len(parts) != 9 or parts[0] != "DATA":
        raise ValueError("Неизвестный формат сообщения")

    values = list(map(int, parts[1:]))
    s1, s2, occupied, angle, alarm, manual, phase, fault = values
    if any(v != -1 and not 2 <= v <= 400 for v in (s1, s2)):
        raise ValueError("Недопустимое расстояние")
    if any(v not in (0, 1) for v in (occupied, alarm, manual, fault)):
        raise ValueError("Недопустимый логический признак")
    if angle not in (0, 90) or phase not in range(4):
        raise ValueError("Недопустимый угол или фаза")
    if fault != int(s1 == -1 or s2 == -1):
        raise ValueError("Несогласованный признак ошибки")
    if (fault or phase != 0) and not occupied:
        raise ValueError("Несогласованная занятость переезда")
    if occupied and (angle != 90 or alarm != 1):
        raise ValueError("Несогласованное состояние шлагбаума")
    if not manual and (angle != 90 * occupied or alarm != occupied):
        raise ValueError("Несогласованный автоматический режим")

    keys = ("sensor1", "sensor2", "occupied", "angle", "alarm",
            "manual", "phase", "fault")
    return "data", dict(zip(keys, values))


class ArduinoConnection:
    def __init__(self, port=PORT):
        self.port = serial.Serial(
            port, BAUDRATE, timeout=0, write_timeout=0.2
        )
        self.buffer = bytearray()
        self.discarding = False

    def read_messages(self):
        messages = []
        chunk = self.port.read(min(self.port.in_waiting, 4096))
        for value in chunk:
            if value == 10:
                if not self.discarding and self.buffer:
                    try:
                        line = self.buffer.decode("ascii").strip()
                        if line:
                            messages.append(parse_message(line))
                    except (ValueError, UnicodeError) as error:
                        messages.append(("invalid", str(error)))
                self.buffer.clear()
                self.discarding = False
            elif not self.discarding:
                self.buffer.append(value)
                if len(self.buffer) > 128:
                    self.buffer.clear()
                    self.discarding = True
                    messages.append(("invalid", "Слишком длинная строка"))
        return messages

    def send_command(self, command):
        if command not in COMMANDS:
            raise ValueError("Неизвестная команда")
        data = (command + "\n").encode("ascii")
        if self.port.write(data) != len(data):
            raise OSError("Команда отправлена не полностью")

    def close(self):
        self.port.close()
