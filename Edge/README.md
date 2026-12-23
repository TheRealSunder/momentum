# Timado Focus Lock · Optional Edge extension

Bring Timado’s countdown into Microsoft Edge. You can skip this folder entirely and still use both [Momentum apps](../README.md). The extension pairs with Timado alone.

## Load the extension

1. Start Timado on the same computer. Keep the repository in a permanent location because Edge loads the files directly.
2. In Edge, open `edge://extensions` and turn on **Developer mode**.
3. Choose **Load unpacked** and select the **Edge** folder containing [manifest.json](manifest.json). No build step is required.
4. Open the browser’s **Extensions** menu and select **Timado Focus Lock**. Pin it if you want to see the countdown on the toolbar.

See [Microsoft’s illustrated guide](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading) for the browser controls.

## Pair with Timado

1. In Timado, open **Settings → Edge extension**. Note the local port and select **Copy extension token**.
2. Open **Timado Focus Lock → Settings** in Edge. Paste the token and match the port shown in Timado. The default is `47321`.
3. Select **Save & test**. Look for **Connected ✓**.

## Try a focus block

In Timado’s **Settings → Edge extension**, choose a mode and select **Save settings**. Changes take effect with the next focus session.

| Mode | What happens during focus |
| --- | --- |
| **Track** | Records time by site without restricting navigation. Start here to check the countdown. |
| **Lock** with **block** | Restricts sites on the BLOCK list. To test it, enter `example.org`, start a focus block, and visit that site. |
| **Lock** with **allow** | Restricts browsing to allowed sites, temporary unlocks, and sites opened directly by a listed page. Add the sites you need before starting. |

Enter one hostname per line, such as `example.org`. Rules cover subdomains too. Lock can redirect tabs that are already open, so save any unfinished forms before testing. When the block ends, check that normal browsing resumes.

## Privacy and troubleshooting

- Edge requests access across sites so the extension can identify the active site and apply navigation rules. It sends site names, durations, and lock events to Timado over `127.0.0.1`. Timado keeps the logs in its local `data` folder.
- The extension stores your token and port in local browser storage. Keep the token and `Timado/data/server.json` private. Never paste the token into a source file or issue.
- **Wrong token** means you should copy the token again from the running Timado instance. If the app is unreachable, check that Timado is open and both ports match.
- After updating the source, choose **Reload** on the extension card at `edge://extensions`. You can also disable or remove the extension there at any time.
