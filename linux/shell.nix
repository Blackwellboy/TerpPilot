# TerpPilot on NixOS: nix-shell linux/shell.nix --run linux/terppilot
# Written from nixpkgs, where all of these names are, and not tried on a real NixOS yet.
{ pkgs ? import <nixpkgs> { } }:
pkgs.mkShell {
  # gobject-introspection tells Python where the libraries of the desktop are
  nativeBuildInputs = with pkgs; [ gobject-introspection ];
  buildInputs = with pkgs; [
    (python3.withPackages (p: with p; [ pygobject3 dbus-python numpy pillow pycairo python-xlib sherpa-onnx ]))
    at-spi2-core gtk3 gtk-layer-shell libayatana-appindicator
    pulseaudio playerctl brightnessctl tesseract libnotify espeak-ng
    wl-clipboard xclip grim
  ];
}
