"""Read and test a Frahm on your own LAN using credentials supplied at runtime."""

import argparse
from getpass import getpass
import sys
from time import monotonic

import tinytuya


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="Amplifier LAN address or hostname")
    parser.add_argument("--device-id", required=True, help="Tuya device ID from your own device")
    parser.add_argument("--key-stdin", action="store_true", help="Read one key line from standard input")
    args = parser.parse_args()
    if args.key_stdin:
        if sys.stdin.isatty():
            parser.error("Pipe a key into --key-stdin, or use the interactive prompt without it.")
        local_key = sys.stdin.readline().rstrip("\r\n")
        sys.stdin = open("CONIN$" if sys.platform == "win32" else "/dev/tty", encoding=sys.stdin.encoding)
    else:
        local_key = getpass("Tuya local key: ")
    if not local_key:
        parser.error("Enter the local key for the selected device.")

    device = tinytuya.Device(
        dev_id=args.device_id,
        address=args.host,
        local_key=local_key,
        connection_timeout=3,
    )
    device.set_version(3.4)
    device.set_socketRetryLimit(1)

    source_tests = {
        "test aux": (124, 127, "AUX", "Optical"),
        "test optical": (127, 124, "Optical", "AUX"),
    }
    input_tests = {"test bluetooth": ("Bluetooth", 120), "test fm": ("FM", 121), "test usb": ("USB", 122)}
    captures = {
        "capture wake": (True, "Run your Tuya power-on scene now."),
        "capture mute": (False, "Press Mute on the remote, wait two seconds, then press it again."),
        "capture eq": (False, "Change only the EQ preset twice. Note the preset names or display codes in order."),
    }
    previous_dps = None
    while True:
        print("Reading amplifier status over LAN...", flush=True)
        result = device.status()
        if "dps" in result:
            dps = result["dps"]
            print(dps)
            if previous_dps is not None:
                changes = {
                    dp: (previous_dps.get(dp), value)
                    for dp, value in dps.items() if previous_dps.get(dp) != value
                }
                print("Changes since previous snapshot:", changes)
            previous_dps = dps
        else:
            print("Status read failed:", result.get("Error", "No DPs returned"))

        action = input(
            "\nEnter for snapshot, test aux, test optical, test bluetooth, test fm, test usb, test vol down, "
            "repeat vol down, test vol up, test power on, test power off, capture wake, capture mute, "
            "capture eq, test eq, test mute, or q to quit: "
        ).strip().lower()
        if action == "q":
            break
        if action == "test eq":
            if result.get("dps", {}).get("110") is not False:
                print("This test requires the amplifier on in the latest snapshot.")
                continue
            response = device.set_value(129, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print("Check the resulting EQ preset on the amplifier display.")
        if action == "test mute":
            if result.get("dps", {}).get("110") is not False:
                print("This test requires the amplifier on in the latest snapshot.")
                continue
            response = device.set_value(112, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print("Check whether the sound changed. Reading back the DPs next.")
        if action in input_tests:
            target, dp = input_tests[action]
            dps = result.get("dps", {})
            if dps.get("110") is not False or dps.get(str(dp)) is not False:
                print(f"This test requires the amplifier on with an input other than {target} selected.")
                continue
            response = device.set_value(dp, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print(f"Check whether the amplifier switched to {target}. Reading back the DPs next.")
        if action in captures:
            standby, instruction = captures[action]
            device.set_socketPersistent(True)
            try:
                baseline = device.status().get("dps", {})
                if baseline.get("110") is not standby:
                    required = "in standby" if standby else "on"
                    print(f"The amplifier must be {required} before capturing.")
                    continue
                print(f"Listening for 15 seconds. {instruction}", flush=True)
                deadline = monotonic() + 15
                observed = baseline.copy()
                while monotonic() < deadline:
                    report = device.receive()
                    if report and "dps" in report:
                        changed = {dp: value for dp, value in report["dps"].items()
                                   if observed.get(dp) != value}
                        if changed:
                            print("LAN update:", changed, flush=True)
                            observed.update(changed)
            finally:
                device.close()
                device.set_socketPersistent(False)
            print("Capture ended. Reading back the DPs next.")
            continue
        if action in ("test power off", "test power on"):
            turning_on = action == "test power on"
            required_state = "in standby" if turning_on else "on"
            if result.get("dps", {}).get("110") is not turning_on:
                print(f"This test requires the amplifier {required_state} in the latest snapshot.")
                continue
            response = device.set_value(109 if turning_on else 110, turning_on)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            target_state = "turned on" if turning_on else "entered standby"
            print(f"Check whether the amplifier {target_state}. Reading back the DPs next.")
        if action == "test vol up":
            if result.get("dps", {}).get("110") is not False:
                print("This test requires the amplifier on in the latest snapshot.")
                continue
            response = device.set_value(113, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print("Check whether the volume increased. Reading back the DPs next.")
        if action in ("test vol down", "repeat vol down"):
            dps = result.get("dps", {})
            expected = action == "repeat vol down"
            if dps.get("110") is not False or dps.get("114") is not expected:
                print(f"This test requires the amplifier on and DP 114 {expected} in the latest snapshot.")
                continue
            response = device.set_value(114, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print("Check whether the volume decreased. Reading back the DPs next.")
        if action in source_tests:
            target_dp, previous_dp, target, previous = source_tests[action]
            dps = result.get("dps", {})
            if dps.get(str(previous_dp)) is not True or dps.get(str(target_dp)) is not False:
                print(f"Select {previous} first and take a fresh snapshot before testing {target}.")
                continue
            response = device.set_value(target_dp, True)
            if response and "Error" in response:
                print("Write response:", response["Error"])
            print(f"Check whether the amplifier switched to {target}. Reading back the source flags next.")


if __name__ == "__main__":
    main()
