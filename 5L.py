from pathlib import Path 
import os 
import sys 
import csv 
import string 
import re
import urllib.parse as up
import subprocess
from collections import Counter, defaultdict
import json

LAB5_DIR = Path(__file__).resolve().parent / "lab5"
LAB5_DIR.mkdir(exist_ok=True, parents=True)
os.chdir(LAB5_DIR)

# E24: Print lines suggesting SQLi (URL-decode first) — IQ-102
with open('E24_access.log') as f:
    FIELDS = ["ip", "ident", "user", "ts", "tz", "request", "status", "bytes"]
    patterns_24 = [
        # re.compile(r'\bselect\b.+?\bfrom\b', re.I)
        re.compile(r'\/login\?user=(admin|root)', re.I),
        re.compile(r'select.+?from', re.I),
        re.compile(r'union|sleep|drop', re.I)
    ]   
    for idx, row in enumerate(csv.DictReader(f, delimiter=" ", quotechar='"', fieldnames=FIELDS), start=1):
        for pattern in patterns_24:
            q_param = row["request"].split()[1]
            # decoded = up.unquote_plus(q_param)
            # print(decoded)
            m = re.search(pattern, q_param)
            print(m)
# Method 2: Use a list of known SQLi signatures
# with open('E24_access.log') as f:
#     SIGS = ["union select", "' or '", " or 1=1", " and 1=1", "'--",
#             "sleep(", "drop table", "@@version", "information_schema"]

#     decoded = up.unquote_plus(up.unquote_plus(url)).lower()
#     for sig in SIGS:
#         if sig in decoded:
#             print(row["ip"], row["status"], row["bytes"], decoded)
#             break


cmd_24 = r'''
        grep -n -i -E \
        -e "select.+from" \
        -e "union|sleep|drop" \
        -e "1=1" \
        -e "/login\?user=(admin|root)" "$0"
'''
r = subprocess.run(
    ["bash", "-c", cmd_24, "E24_access.log"],
    capture_output=True,
    check=True,
    timeout=15
)
print(r.stdout.decode())
# E25: Most active source IP in Netflow (flows vs bytes) — IQ-103
print('E25: Most active source IP in Netflow (flows vs bytes) — IQ-103')
with open('E25_E31_netflow.csv') as f:
    by_ip = Counter()
    by_byte = Counter()
    for idx, row in enumerate(csv.DictReader(f), start=1):
        # print(row, idx)
        by_ip[row["src_ip"]] += 1
        by_byte[row["src_ip"]] += int(row["bytes"])
    [print(f"By IP {k}: {v}") for k, v in by_ip.items()]
    [print(f"By bytes {k}: {v}") for k, v in by_byte.items()]
    print(f"Top by flows {by_ip.most_common(1)}")
    print(f"Top by bytes {by_byte.most_common(1)}")
print('E25: Script approach')

script_25 = r'''
    echo "By IP";
    awk -F, '{print $2}' "$0" | sort | uniq -c | sort -nrk1,1;
    echo "By Bytes";
    awk -F',' 'NR>1 {sum[$2]+=$6} END {for (ip in sum) print sum[ip], ip}' "$0" | sort -nrk1,1;
'''
r = subprocess.run(
    ["bash", "-c", script_25, "E25_E31_netflow.csv"],
    check=True,
    capture_output=True,
    timeout=15
)
print(r.stdout.decode())
print(r.stderr.decode())
# E26: Events per minute (time bucketing)
print('# E26: Events per minute (time bucketing)')
with open('E26_app_events.log') as f:
    FIELDS = ["tz", "level", "msg"]
    by_minute = Counter()
    for idx, row in enumerate(csv.DictReader(f, fieldnames=FIELDS), start=1):
        minute = row["tz"].split(":")[1]
        by_minute[minute] += 1
    [print(f"By minute {k}: {v}") for k, v in by_minute.items()]
    total = sum(by_minute.values())
    first, last = int(min(by_minute.keys())), int(max(by_minute.keys()))
    avg_per_min = total / (last - first+1)
    print(f"{avg_per_min:.3f}")
    # for i in range(by_minute.items()[::-1])
print('E26: Script approach')

script_26 = r'''
    awk 'NR > 1 {
    minute = substr($1, 1, 16);
    sum[minute]++;
    total++;
    }
    END {
    for (min in sum)
      print min, sum[min];
    print "Total Events:", total;
    print "AVG event per minute", total/length(sum);
    }' "$0"
'''
r = subprocess.run(
    ["bash", "-c", script_26, "E26_app_events.log"],
    check=True,
    capture_output=True,
    timeout=15
)
print(r.stdout.decode())
print(r.stderr.decode())

# E27: Brute-force candidates: 3+ failures with first and last time
print('E27: Brute force')
with open('E27_E30_auth.log') as f:
    # Revise about pattern in text, group capturing
    pattern_27 = re.compile(r'(\S+ \S+) sshd\[\d+\]: Failed password for (.+) from (\S+)')
    m = re.findall(pattern_27, f.read())
    by_user = {}
    for ts, user, ip in m:
         # return the first rec or return default val
        rec = by_user.setdefault(user, {"ip": ip, "first": ts, "last": ts, "count": 0})
        rec["count"]+=1
        if rec["last"] < ts: rec["last"] = ts
    # Revise about json dump
    candidates = {k: {**v} for k, v in by_user.items() if v["count"]>=3}
    print(json.dumps(candidates, indent=2))
# replace the whole part and keep them
# instead of array of object, mutiple array, dict to hold info
script_27 = r'''
    grep "Failed password" "$0" \
    | sed -E 's/for (.* )?([^ ]+) from/for \2 from/i' \
    | awk '{
        for (i=1;i<NF;i++){
            if($i == "for"){
                user = $(i+1)
                check[user]++
                ts = $1 " " $2
                if(!first[user]) first[user] = ts
                if (last[user] < ts)
                    last[user] = ts
                break
            }
        }
    }
        END {
            for (u in check){
                if(check[u] >=3){
                    print "User:", u, "Total:", check[u], "First attempt:", first[u], "Last attempt", last[u] 
                    printf "User: %s | Total: %d | First attempt: %s | Last attempt: %s\n", u, check[u], first[u], last[u]
                }
            }
        }
    '
'''
r=subprocess.run(
    ["bash", "-c", script_27, "E27_E30_auth.log"],
    check=True,
    capture_output=True,
    text=True
)

print(r.stdout)

# E28: Correlate two logs with a hashmap of lists — IQ-101
print('# E28: Correlate two logs with a hashmap of lists')
with open('E28_firewall.log') as f:
    FIELDS_NAME_FIREWALL = ["tx1", "tx2", "src", "dport", "action"]
    FIELDS_NAME_PROXY = ["tx1", "tx2", "client", "host"]
    px_dict = defaultdict(lambda: {"denied":{"visited_hosts": [], "denied_ports":[]}, "first_ts": None, "last_ts": None})
    for idx, row in enumerate(csv.DictReader(f, delimiter=" ", fieldnames=FIELDS_NAME_FIREWALL), start=1):
        # print(idx, row)
        src_val = row["src"].lstrip("src=")
        dport_val = row["dport"].lstrip("dport=")
        action_val = row["action"].lstrip("action=")
        # px_dict["src"] = src_val
        if action_val == "DENY":
            px_dict[src_val]["denied"]["denied_ports"].append(dport_val)
        ts = row["tx1"] + " " + row["tx2"]
        if px_dict[src_val]["first_ts"] is None: px_dict[src_val]["first_ts"] = ts
        if px_dict[src_val]["last_ts"] is None or px_dict[src_val]["last_ts"] < ts: px_dict[src_val]["last_ts"] = ts
    with open('E28_proxy.log') as p:
        for idx, row in enumerate(csv.DictReader(p, delimiter=" ", fieldnames=FIELDS_NAME_PROXY), start=1):
            client_val = row["client"].lstrip("client=")
            host_val = row["host"].lstrip("host=")
            px_dict[client_val]["denied"]["visited_hosts"].append(host_val)
correlate_dict = {k: {**v} for k, v in px_dict.items()}
print(json.dumps(correlate_dict, indent=2))
# E29: Enrich alerts with hostnames (UNKNOWN if missing)
print('# E29: Enrich alerts with hostnames')
FIELDS_NAME_E29_HOSTS = ["ip", "hostname"]
FIELDS_NAME_E29_ALERTS = ["alert_id", "timestamp","src_ip","rule"]

with open('E29_hosts.csv') as f:
    host_dict = {}
    for id, row, in enumerate(csv.DictReader(f, delimiter=",", fieldnames=FIELDS_NAME_E29_HOSTS), start=1):
        ip_val = row["ip"]
        host_val = row["hostname"]
        host_dict[ip_val] = host_val
        
with open('E29_alerts.csv') as src_file, open('E29_enriched_alerts.csv', "w", newline="") as out_file:
    unknown = total = 0
    # alert_dict = defaultdict(lambda: {"alert_id": "", "timestamp":"", "src_ip":"", "rule":""})
    # for id, row, in enumerate(csv.DictReader(src_file, delimiter=",", fieldnames=FIELDS_NAME_E29_ALERTS), start=1):
    #     src_ip_val = row["src_ip"]
    try:
        reader = csv.DictReader(src_file)
        writer = csv.DictWriter(out_file, fieldnames=reader.fieldnames + ["hostname"], lineterminator="\n")
        writer.writeheader()
        print(reader.fieldnames)
        for row in reader:
            src_ip_val = row["src_ip"]
            total+=1
            row["hostname"] = host_dict.get(src_ip_val, "UNKNOWN")
            if row["hostname"] == "UNKNOWN":
                unknown+=1
            writer.writerow(row)
        print(f"Total written rows {total} - total unknown rows {unknown}")
    except Exception as e:
        print(f"An error occurred: {e}")

# E30: Suspicious success: fail, then ok, per user
print('# E30: Suspicious success: fail, then ok, per user')
with open('E27_E30_auth.log') as f:
    pattern_30 = re.compile(r'(\S+ \S+) sshd\[.*\]: (\S+) password for (.+) from .*')
    m = re.findall(pattern_30, f.read())
    failed_user = Counter()
    sus_user = set()
    for ts, status, user in m:
        if status == 'Failed':
            failed_user[user] += 1
        else:
            if failed_user[user] > 3:
                sus_user.add(user)
    
    [print(u) for u in sus_user]
# E31: Port-scan detection: unique destinations per source
print('# E31: Port-scan detection: unique destinations per source')
with open('E25_E31_netflow.csv') as f:
    src_port_dict = defaultdict(lambda: {"pairs": set()})
    for idx, row in enumerate(csv.DictReader(f), start=1):
        port_val = row["dst_port"]
        dst_val = row["dst_ip"]
        src_port_dict[row["src_ip"]]["pairs"].add((dst_val, port_val))
    
    res_e31 = {k: {"pairs":sorted(v["pairs"])} for k, v in src_port_dict.items()}
    # print(json.dumps(res_e31, indent=2))
    with open('E31_port_scan.json', 'w') as outfile:
        json.dump(res_e31,outfile, indent=2)
        
        