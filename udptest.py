
import socket
from time import sleep

espcam_ip = "192.168.1.111"
espcam_port = 4210
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
for i in range(10):
    sendstr = f"ENROLL frfr {i}"
    sleep(0.5)
    sock.sendto(sendstr.encode("utf-8"), (espcam_ip, espcam_port))