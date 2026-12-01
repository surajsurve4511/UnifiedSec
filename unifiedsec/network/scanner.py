"""
Wrapper for Scapy to provide high-level, Pandas-like API for network operations.
"""
from typing import List, Dict

def _import_scapy():
    try:
        from scapy.all import IP, TCP, Ether, ARP, sr1, srp
        return IP, TCP, Ether, ARP, sr1, srp
    except ImportError:
        raise ImportError("Scapy is required for the network module. Install with 'pip install unifiedsec[network]'")

def tcp_syn_scan(target_ip: str, ports: List[int], timeout: float = 1.0) -> Dict[int, str]:
    """
    Perform a TCP SYN scan against a target IP for specific ports.
    Abstracts away Scapy's packet stacking and response parsing.
    """
    IP, TCP, _, _, sr1, _ = _import_scapy()
    
    results = {}
    for port in ports:
        packet = IP(dst=target_ip) / TCP(dport=port, flags="S")
        response = sr1(packet, timeout=timeout, verbose=0)
        
        if response is None:
            results[port] = "Filtered"
        elif response.haslayer(TCP):
            if response.getlayer(TCP).flags == 0x12: # SYN-ACK
                results[port] = "Open"
                # Send RST to close gracefully
                sr1(IP(dst=target_ip) / TCP(dport=port, flags="R"), timeout=timeout, verbose=0)
            elif response.getlayer(TCP).flags == 0x14: # RST-ACK
                results[port] = "Closed"
    
    return results

def arp_scan(network: str, timeout: float = 2.0) -> List[Dict[str, str]]:
    """
    Perform an ARP ping to discover hosts on a local network (e.g., '192.168.1.0/24').
    """
    _, _, Ether, ARP, _, srp = _import_scapy()
    
    packet = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=network)
    answered, _ = srp(packet, timeout=timeout, verbose=0)
    
    hosts = []
    for sent, received in answered:
        hosts.append({'ip': received.psrc, 'mac': received.hwsrc})
        
    return hosts
