"""
Router implementation using UDP sockets

@author:
@version: 2026.12
"""

import argparse
import logging
import random
import select
import socket
import time

THIS_HOST = "localhost"
BASE_PORT = 4300
sock = None
my_table = {}


def read_config_file(filename: str) -> tuple[set, dict]:
    """Read config file"""
    try:
        f = open(filename)
        lines = f.readlines()
        f.close()
    except FileNotFoundError:
        raise FileNotFoundError(
            "Could not find the specified configuration file " + filename
        )

    neighbors = set()
    routing_table = {}
    my_section = False

    for line in lines:
        line = line.strip()
        if line == "":
            my_section = False
            continue

        parts = line.split()
        if len(parts) == 1:
            if parts[0] == THIS_HOST:
                my_section = True
            else:
                my_section = False
        else:
            if my_section == True:
                neigh = parts[0]
                cost = int(parts[1])
                neighbors.add(neigh)
                routing_table[neigh] = [cost, neigh]

    return neighbors, routing_table


def format_update(routing_table: dict) -> bytes:
    """Format update message"""
    msg = bytearray()
    msg.append(0)
    for dest in routing_table:
        cost = routing_table[dest][0]
        msg.extend(socket.inet_aton(dest))
        msg.append(cost)
    return bytes(msg)


def parse_update(msg: bytes, neigh_addr: str, routing_table: dict) -> bool:
    """Update routing table"""
    updated = False
    cost_to_neigh = routing_table[neigh_addr][0]

    i = 1
    while i + 4 < len(msg):
        dest = socket.inet_ntoa(msg[i:i + 4])
        cost = msg[i + 4]
        i = i + 5

        if dest == THIS_HOST:
            continue

        new_cost = cost_to_neigh + cost
        if dest not in routing_table or new_cost < routing_table[dest][0]:
            routing_table[dest] = [new_cost, neigh_addr]
            updated = True

    return updated


def send_update(node: str) -> None:
    """Send update"""
    msg = format_update(my_table)
    port = BASE_PORT + int(node.split(".")[-1])
    sock.sendto(msg, (node, port))


def format_hello(msg_txt: str, src_node: str, dst_node: str) -> bytes:
    """Format hello message"""
    msg = bytearray()
    msg.append(1)
    msg.extend(socket.inet_aton(src_node))
    msg.extend(socket.inet_aton(dst_node))
    msg.extend(msg_txt.encode())
    return bytes(msg)


def parse_hello(msg: bytes, routing_table: dict) -> str:
    """Parse the HELLO message"""
    src = socket.inet_ntoa(msg[1:5])
    dst = socket.inet_ntoa(msg[5:9])
    text = msg[9:].decode()

    if dst == THIS_HOST:
        return "Received " + text + " from " + src
    else:
        next_hop = routing_table[dst][1]
        return "Forwarded " + text + " to " + next_hop


def send_hello(msg_txt: str, src_node: str, dst_node: str, routing_table: dict) -> None:
    """Send a message"""
    msg = format_hello(msg_txt, src_node, dst_node)
    next_hop = routing_table[dst_node][1]
    port = BASE_PORT + int(next_hop.split(".")[-1])
    sock.sendto(msg, (next_hop, port))


def print_status(routing_table: dict) -> None:
    """Print status"""
    print("Destination      Cost    Next Hop")
    print("---------------------------------")
    for dest in routing_table:
        cost = routing_table[dest][0]
        nxt = routing_table[dest][1]
        print(dest + "\t" + str(cost) + "\t" + nxt)
    print()


def route(neighbors: set, routing_table: dict, timeout: int = 5):
    """Router's main loop"""
    global sock, my_table
    my_table = routing_table

    ubuntu_release = [
        "Plucky Puffin",
        "Oracular Oriole",
        "Noble Numbat",
        "Mantic Minotaur",
        "Lunar Lobster",
        "Kinetic Kudu",
        "Jammy Jellyfish",
        "Impish Indri",
        "Hirsute Hippo",
        "Groovy Gorilla",
        "Focal Fossa",
        "Eoam Ermine",
        "Disco Dingo",
        "Cosmic Cuttlefish",
        "Bionic Beaver",
        "Artful Aardvark",
    ]

    port = BASE_PORT + int(THIS_HOST.split(".")[-1])
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((THIS_HOST, port))

    print("Router " + THIS_HOST + " started on port " + str(port))
    print_status(routing_table)

    for n in neighbors:
        send_update(n)

    last_update = time.time()
    last_hello = time.time()

    while True:
        ready, _, _ = select.select([sock], [], [], 1)

        if len(ready) > 0:
            data, addr = sock.recvfrom(1024)
            sender = addr[0]
            msg_type = data[0]

            if msg_type == 0:
                changed = parse_update(data, sender, routing_table)
                if changed == True:
                    print("Got UPDATE from " + sender)
                    print_status(routing_table)
                    for n in neighbors:
                        send_update(n)

            elif msg_type == 1:
                result = parse_hello(data, routing_table)
                print(result)
                if result.startswith("Forwarded"):
                    dst = socket.inet_ntoa(data[5:9])
                    next_hop = routing_table[dst][1]
                    nport = BASE_PORT + int(next_hop.split(".")[-1])
                    sock.sendto(data, (next_hop, nport))

        now = time.time()

        if now - last_update >= timeout:
            for n in neighbors:
                send_update(n)
            last_update = now

        if now - last_hello >= timeout * 2:
            if len(routing_table) > 0:
                dst = random.choice(list(routing_table.keys()))
                text = random.choice(ubuntu_release)
                send_hello(text, THIS_HOST, dst, routing_table)
            last_hello = now


def main():
    """Main function"""
    global THIS_HOST

    arg_parser = argparse.ArgumentParser(description="UDP router")
    arg_parser.add_argument("-c", "--config", type=str, required=True, help="Config file")
    arg_parser.add_argument("host", type=str, help="This router IP")
    arg_parser.add_argument("-d", "--debug", action="store_true", help="Enable logging.DEBUG mode")
    args = arg_parser.parse_args()

    logger = logging.getLogger("root")
    if args.debug:
        logger.setLevel(logging.DEBUG)
    else:
        logger.setLevel(logging.WARNING)
    logging.basicConfig(format="%(levelname)s: %(message)s", level=logger.level)

    THIS_HOST = args.host
    neighbors, routing_table = read_config_file(args.config)
    route(neighbors, routing_table)


if __name__ == "__main__":
    main()
