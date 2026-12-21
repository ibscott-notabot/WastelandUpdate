# Wild Wasteland · Inca + The Courier 1.2.1

An unofficial community build tool for Europa Universalis IV 1.37.5 on Windows. Choose the original Wild Wasteland campaign in 2290 or begin in January 2282 and decide the fate of the Mojave. The later bookmark never overrides a running campaign.

This repository contains the build tool and documentation. Players supply both original mods and EU4 locally. The tool runs offline with the Python standard library. It leaves the game, Workshop subscriptions, saves and playsets untouched.

## Build a local copy

1. Install EU4 1.37.5 and Python 3.12. Subscribe to [Wild Wasteland](https://steamcommunity.com/sharedfiles/filedetails/?id=2973202821) and [Fallout](https://steamcommunity.com/sharedfiles/filedetails/?id=2068586727). Wait for both downloads to finish.
2. Open PowerShell in a writable copy of this project outside Steam. Adjust the game path in the command below. For a separate Steam library, add `--workshop "E:\SteamLibrary\steamapps\workshop\content\236850"`.
3. Run the command and wait for **Verified**. A new output folder is required. Allow at least 2 GB of free space.

```powershell
py -3.12 .\build.py "D:\SteamLibrary\steamapps\common\Europa Universalis IV"
```

4. Close the launcher. Copy both `WWCourier` and `WWCourier.mod` from `Courier-1.2.1\mod` into your EU4 Documents folder under `Paradox Interactive\Europa Universalis IV\mod`. If either already exists, preserve that version separately first. Do not merge folders.
5. Restart the launcher. Use a fresh playset with only **Fallout: Wild Wasteland - Inca + The Courier** enabled. Leave both original Workshop items installed and disabled. Start a new English single-player campaign on the historical map.

The tool checks all 6,173 output files against the tested local edition before creating the launcher entry. An upstream change can cause verification to fail. Keep unverified output out of the launcher. To build again, specify a fresh directory with `--output`. To go back, switch to your earlier playset.

## Playing 2282

Shady Sands leads 34 self-governing states. They share defense and cannot fight each other. Members may leave at peace. Federal possession of Shady Sands, the Hub, the Boneyard, Dayglow and Maxson counts toward ratification. At peace, reserve a year of income and select **Ratify the New California Republic**.

After ratification, use **Administrate Subject** to invite one member at a time. Both countries must be at peace. The member needs at least +100 opinion and under 50% liberty desire. A favorable vote begins a 365-day review. Either side can cancel. Completion costs the NCR 100 diplomatic power and ends play as the absorbed state.

To secede from the NCR, give notice and complete withdrawal at least 365 days later. Both steps require peace, +1 stability and 100 administrative power available. Only completion spends the power.

## Feedback

Include the game version, start date, country, in-game date, enabled mods and the last action before a problem. Remove personal paths and account details from any excerpts. Avoid posting crash dumps or entire logs. Multiplayer, older saves and other EU4 versions are unverified.

## Credits and status

Vawser and Marschall Vorwärts developed Wild Wasteland. Credits across the two original releases also include Xylozi, MathiasGraf, Knight of Ni, Fedora the Explorer, Fredbob396 and Alanthemoderate. The two Workshop pages above are the original sources. Their creators retain credit for their work.

This is an unofficial community project. I’ll take this project down as soon as the original authors request it or release their own update. Please do not redistribute generated game or mod files without permission.
