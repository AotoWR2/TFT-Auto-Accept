// Fetch only public metadata. The file and its computed digest stay in the browser.
const picker = document.querySelector('#file');
const statusLine = document.querySelector('#result');
const hashes = new Map();
async function loadRelease() {
  const response = await fetch('https://api.github.com/repos/AotoWR2/TFT-Auto-Accept/releases/latest', {
    credentials: 'omit', cache: 'no-store', referrerPolicy: 'no-referrer'
  });
  if (!response.ok) throw Error();
  const release = await response.json();
  const assets = release.assets.filter(a => a.name === 'TFTQueue-Setup-x64.exe' ||
    /^TFTQueue-\d+(?:\.\d+)+-portable-x64\.zip$/.test(a.name));
  if (assets.length !== 2 || assets.some(a => !/^sha256:[0-9a-f]{64}$/.test(a.digest))) throw Error();
  for (const asset of assets) {
    const hash = asset.digest.slice(7);
    hashes.set(hash, asset);
    const link = document.createElement('a');
    link.href = 'https://www.virustotal.com/gui/file/' + hash;
    link.textContent = asset.name.endsWith('.exe') ? 'Installer on VirusTotal ↗' : 'Portable ZIP on VirusTotal ↗';
    document.querySelector('#reports').append(link);
  }
  statusLine.textContent = 'Select the original installer or ZIP for ' + release.tag_name + '.';
  picker.disabled = false;
  picker.onchange = async () => {
    const file = picker.files[0];
    if (!file) return;
    if (![...hashes.values()].some(a => a.size === file.size)) {
      statusLine.textContent = 'File size differs from both downloads for ' + release.tag_name + '. Check the version before running it.';
      return;
    }
    picker.disabled = true;
    statusLine.textContent = 'Checking SHA-256 locally…';
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
      const match = hashes.get(hex);
      statusLine.textContent = match ? 'SHA-256 matches ' + match.name + ' (' + release.tag_name + ').' :
        'SHA-256 mismatch. Do not run this file. Download a fresh copy from GitHub.';
    } catch {
      statusLine.textContent = 'Could not verify this file. Check its SHA-256 manually.';
    } finally {
      picker.disabled = false;
    }
  };
}
loadRelease().catch(() => {
  statusLine.textContent = 'Could not load release hashes. Use the manual verification instructions below.';
});
