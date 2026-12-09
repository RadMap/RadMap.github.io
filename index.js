// Latest release: show version and point download links at the installer.
fetch("https://api.github.com/repos/RadMap/RadMap/releases/latest")
    .then((response) => response.json())
    .then((result) => {
        if (result.tag_name) {
            document.getElementById("version").textContent = result.tag_name;
        }
        // Pick the installer by name: a release also carries its checksum file,
        // and the order of a release's assets is not guaranteed.
        const assets = result.assets || [];
        const installer = assets.find((a) => a.name === "RadMap_setup.exe");
        if (installer) {
            document.querySelectorAll(".download-link").forEach((a) => { a.href = installer.browser_download_url; });
            showChecksum(installer, assets.find((a) => a.name === "RadMap_setup.exe.sha256"));
        }
    })
    .catch(() => {
        // Keep the fallback link to the GitHub releases page.
    });

// SHA-256 of the installer under the Download button.  GitHub reports it for
// each uploaded release file as digest "sha256:<hex>" (empty for files uploaded
// before GitHub computed digests).  The .sha256 file itself cannot be read from
// here — GitHub's downloads send no CORS header — so it is only linked.
function showChecksum(installer, checksumFile) {
    const match = /^sha256:([0-9a-f]{64})$/i.exec(installer.digest || "");
    if (!match) return;
    const hash = match[1].toLowerCase();

    const value = document.getElementById("checksum-value");
    value.textContent = `${hash.slice(0, 8)}…${hash.slice(-8)}`;
    value.title = hash;

    const copy = document.getElementById("checksum-copy");
    copy.addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(hash);
            copy.textContent = "copied";
            setTimeout(() => { copy.textContent = "copy"; }, 1500);
        } catch (e) {
            // No clipboard access: show the full value selected, to copy by hand.
            value.textContent = hash;
            getSelection().selectAllChildren(value);
        }
    });

    if (checksumFile) {
        const link = document.getElementById("checksum-file");
        link.href = checksumFile.browser_download_url;
        link.hidden = false;
        document.getElementById("checksum-file-sep").hidden = false;
    }
    document.getElementById("checksum").hidden = false;
}

// Theme toggle (light / dark), remembered per browser.
const themeToggle = document.getElementById("themeToggle");
themeToggle.addEventListener("click", () => {
    const root = document.documentElement;
    const current = root.dataset.theme
        || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = current === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try { localStorage.setItem("radmap-theme", next); } catch (e) {}
});

// Mobile menu.
const menu = document.getElementById("menu");
const menuToggle = document.getElementById("menuToggle");
const setMenu = (open) => {
    menu.classList.toggle("open", open);
    menuToggle.setAttribute("aria-expanded", String(open));
};
menuToggle.addEventListener("click", () => setMenu(!menu.classList.contains("open")));
menu.addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });

// Workflow stepper (tabs with arrow-key navigation).
const tabs = [...document.querySelectorAll('.step-tabs [role="tab"]')];
const selectStep = (index, focus) => {
    tabs.forEach((tab, i) => {
        const selected = i === index;
        tab.setAttribute("aria-selected", String(selected));
        tab.tabIndex = selected ? 0 : -1;
        tab.classList.toggle("done", i < index);
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !selected;
    });
    if (focus) tabs[index].focus();
};
tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => selectStep(i));
    tab.addEventListener("keydown", (e) => {
        const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
        if (step) {
            e.preventDefault();
            selectStep((i + step + tabs.length) % tabs.length, true);
        }
    });
});

// Screenshots: a gallery over the page.  The menu's "Screenshots" opens it, and so does
// #screenshots in the address, so it can be linked to.  Tabs and the arrow keys switch
// pictures; Esc, the close button or a click outside the frame closes it.
const gallery = document.getElementById("screenshots");
const galleryTabs = [...gallery.querySelectorAll('[role="tab"]')];
const showShot = (index, focus) => {
    galleryTabs.forEach((tab, i) => {
        const selected = i === index;
        tab.setAttribute("aria-selected", String(selected));
        tab.tabIndex = selected ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !selected;
    });
    if (focus) galleryTabs[index].focus();
};
galleryTabs.forEach((tab, i) => tab.addEventListener("click", () => showShot(i)));
gallery.addEventListener("keydown", (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const current = galleryTabs.findIndex((tab) => tab.getAttribute("aria-selected") === "true");
    showShot((current + step + galleryTabs.length) % galleryTabs.length, true);
});
const openGallery = () => {
    if (gallery.open) return;
    // Nothing loads before the gallery is opened; then all of them load at once, so a
    // tab never shows an empty frame while its picture arrives.
    gallery.querySelectorAll("img").forEach((img) => { img.loading = "eager"; });
    gallery.showModal();
};
document.querySelectorAll('a[href="#screenshots"]').forEach((a) => {
    a.addEventListener("click", (e) => { e.preventDefault(); openGallery(); });
});
gallery.querySelector(".gallery-close").addEventListener("click", () => gallery.close());
gallery.addEventListener("click", (e) => { if (e.target === gallery) gallery.close(); });
gallery.addEventListener("close", () => {
    if (location.hash === "#screenshots") history.replaceState(null, "", location.pathname + location.search);
});
if (location.hash === "#screenshots") openGallery();

document.getElementById("year").textContent = new Date().getFullYear();
