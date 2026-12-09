#include <cmath>
#include <cstdint>
#include <vector>

#include "TestHarness.h"

#include "Terrain/GroundClasses.h"

using namespace Terrain;

OV_TEST(GroundColorsAreClassified)
{
	// A mata escura (verde dominante, mas pouco brilho), a areia clara e a terra avermelhada, em linear.
	const FGroundWeights Forest = ClassifyColor(0.025f, 0.045f, 0.020f);
	OV_CHECK(Forest.Mato > 0.95f);
	const FGroundWeights Sand = ClassifyColor(0.50f, 0.42f, 0.30f);
	OV_CHECK(Sand.Areia > 0.95f);
	const FGroundWeights Soil = ClassifyColor(0.20f, 0.12f, 0.07f);
	OV_CHECK(Soil.Terra > 0.95f);
	for (const FGroundWeights& W : {Forest, Sand, Soil})
	{
		OV_CHECK(std::abs(W.Mato + W.Areia + W.Terra - 1.0f) < 1e-5f);
	}
}

OV_TEST(GroundClassMapIsSmoothAndNormalized)
{
	// Uma imagem de 64 × 64: mata na metade esquerda, areia na direita, com a fronteira dura no meio.
	const int Size = 64;
	std::vector<uint8_t> Rgb(static_cast<size_t>(Size) * Size * 3);
	for (int Y = 0; Y < Size; ++Y)
	{
		for (int X = 0; X < Size; ++X)
		{
			uint8_t* Pixel = &Rgb[(static_cast<size_t>(Y) * Size + X) * 3];
			if (X < Size / 2) { Pixel[0] = 45; Pixel[1] = 60; Pixel[2] = 40; }   // sRGB da mata
			else { Pixel[0] = 188; Pixel[1] = 170; Pixel[2] = 150; }               // sRGB da areia
		}
	}
	const std::vector<uint8_t> Map = BuildGroundClassMap(Rgb, Size, Size, 32, 1.5);
	OV_CHECK(Map.size() == 32u * 32u * 4u);
	auto Mato = [&](int X, int Y) { return Map[(static_cast<size_t>(Y) * 32 + X) * 4 + 0]; };
	auto Areia = [&](int X, int Y) { return Map[(static_cast<size_t>(Y) * 32 + X) * 4 + 1]; };
	// Longe da fronteira, cada lado é do seu tipo; na fronteira, os dois se misturam, sem degrau.
	OV_CHECK(Mato(2, 16) > 240 && Areia(29, 16) > 240);
	OV_CHECK(Mato(15, 16) > 64 && Mato(15, 16) < 230);
	OV_CHECK(Mato(15, 16) > Mato(16, 16) && Mato(16, 16) > Mato(17, 16));
	for (size_t Pixel = 0; Pixel < Map.size(); Pixel += 4)
	{
		const int Total = Map[Pixel] + Map[Pixel + 1] + Map[Pixel + 2];
		OV_CHECK(Total >= 253 && Total <= 257);
	}
	OV_CHECK(BuildGroundClassMap({}, 0, 0, 32, 1.0).empty());
}

OV_TEST(GroundClassMapFillsTheMissingData)
{
	// Areia em volta e um buraco preto no meio (o Cesium recortado sob o mapa, na foto do entorno): o buraco não pode
	// virar terra, nem espalhar terra em volta; ele recebe o tipo dos vizinhos.
	const int Size = 64;
	std::vector<uint8_t> Rgb(static_cast<size_t>(Size) * Size * 3);
	for (int Y = 0; Y < Size; ++Y)
	{
		for (int X = 0; X < Size; ++X)
		{
			uint8_t* Pixel = &Rgb[(static_cast<size_t>(Y) * Size + X) * 3];
			const bool bHole = X >= 20 && X < 44 && Y >= 20 && Y < 44;
			Pixel[0] = bHole ? 0 : 188;
			Pixel[1] = bHole ? 0 : 170;
			Pixel[2] = bHole ? 0 : 150;
		}
	}
	const std::vector<uint8_t> Map = BuildGroundClassMap(Rgb, Size, Size, 32, 1.0);
	auto Areia = [&](int X, int Y) { return Map[(static_cast<size_t>(Y) * 32 + X) * 4 + 1]; };
	auto Terra = [&](int X, int Y) { return Map[(static_cast<size_t>(Y) * 32 + X) * 4 + 2]; };
	OV_CHECK(Areia(16, 16) > 240);  // no meio do buraco, areia, como em volta
	OV_CHECK(Areia(9, 16) > 240);   // logo fora da borda do buraco, nada de terra espalhada
	OV_CHECK(Terra(16, 16) < 15 && Terra(9, 16) < 15);
}
