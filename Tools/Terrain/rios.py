#!/usr/bin/env python3
"""Baixa os rios e córregos de um sítio do OpenStreetMap e os grava nos metros do jogo.

Uso: Tools/Terrain/rios.py <latitude> <longitude> <meia_largura_m> <saida.txt>
     Tools/Terrain/rios.py -2.31770 -44.36779 10000 Data/Sites/Alcantara/rios.txt

Pede ao Overpass (a API de consulta do OSM) os caminhos com waterway=river, stream, tidal_channel ou canal num quadrado
de 2 × meia_largura metros em volta do sítio, e converte cada ponto para os eixos do mundo do jogo: origem no sítio,
X para leste, Y para sul, em metros, pelo plano tangente do elipsoide WGS84 (o mesmo do Cesium). O sentido de cada
caminho no OSM é o da correnteza: o primeiro ponto é a nascente, o último, a foz.

O arquivo de saída tem uma linha por curso d'água: "<tipo> <largura_m> x0 y0 x1 y1 ...". A largura vem da etiqueta
width do OSM quando existe; senão, do tipo (LARGURA). Os dados são do OpenStreetMap e ficam sob a licença ODbL: o
arquivo leva a atribuição no cabeçalho, e ele é lido por Terrain::LoadRivers.
"""
import json
import math
import sys
import urllib.parse
import urllib.request

OVERPASS = "https://overpass-api.de/api/interpreter"
TIPOS = ("river", "stream", "tidal_channel", "canal")
# Larguras típicas, em metros, quando o OSM não diz: um rio pequeno do litoral, um córrego e um canal de maré.
LARGURA = {"river": 25.0, "stream": 6.0, "tidal_channel": 30.0, "canal": 10.0}

# WGS84
A = 6378137.0
F = 1.0 / 298.257223563
E2 = F * (2.0 - F)


def ecef(lat, lon, height=0.0):
    lat, lon = math.radians(lat), math.radians(lon)
    n = A / math.sqrt(1.0 - E2 * math.sin(lat) ** 2)
    return ((n + height) * math.cos(lat) * math.cos(lon),
            (n + height) * math.cos(lat) * math.sin(lon),
            (n * (1.0 - E2) + height) * math.sin(lat))


def to_game(lat0, lon0):
    """Converte (lat, lon) para (X leste, Y sul) em metros, no plano tangente em (lat0, lon0)."""
    ox, oy, oz = ecef(lat0, lon0)
    phi, lam = math.radians(lat0), math.radians(lon0)
    east = (-math.sin(lam), math.cos(lam), 0.0)
    north = (-math.sin(phi) * math.cos(lam), -math.sin(phi) * math.sin(lam), math.cos(phi))

    def convert(lat, lon):
        x, y, z = ecef(lat, lon)
        d = (x - ox, y - oy, z - oz)
        e = sum(a * b for a, b in zip(d, east))
        n = sum(a * b for a, b in zip(d, north))
        return e, -n
    return convert


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    lat0, lon0, half, out = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    dlat = half / 110574.0
    dlon = half / (111320.0 * math.cos(math.radians(lat0)))
    box = f"{lat0 - dlat},{lon0 - dlon},{lat0 + dlat},{lon0 + dlon}"
    query = f'[out:json][timeout:90];way["waterway"~"^({"|".join(TIPOS)})$"]({box});out geom;'
    request = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": "OrbitalVentures-dev"})
    with urllib.request.urlopen(request, timeout=120) as response:
        elements = json.load(response)["elements"]

    convert = to_game(lat0, lon0)
    lines = []
    for element in sorted(elements, key=lambda e: e["id"]):
        tags = element.get("tags", {})
        kind = tags.get("waterway")
        points = element.get("geometry", [])
        if kind not in TIPOS or len(points) < 2:
            continue
        try:
            width = float(tags.get("width", "").replace(",", ".").split()[0])
        except (ValueError, IndexError):
            width = LARGURA[kind]
        xy = [convert(p["lat"], p["lon"]) for p in points]
        coords = " ".join(f"{x:.1f} {y:.1f}" for x, y in xy)
        lines.append(f"{kind} {width:.1f} {coords}  # osm way {element['id']}")

    with open(out, "w", encoding="utf-8") as handle:
        handle.write("# Rios e córregos do OpenStreetMap (© colaboradores do OpenStreetMap, licença ODbL:\n")
        handle.write("# https://www.openstreetmap.org/copyright). Gerado por Tools/Terrain/rios.py.\n")
        handle.write(f"# Sítio em ({lat0}, {lon0}), quadrado de {2 * half:.0f} m. Uma linha por curso d'água, da nascente à foz:\n")
        handle.write("# <tipo> <largura_m> x0 y0 x1 y1 ... (m; X para leste, Y para sul, a partir do sítio)\n")
        handle.write("\n".join(lines) + "\n")
    print(f"{len(lines)} cursos d'água em {out}")


if __name__ == "__main__":
    main()
