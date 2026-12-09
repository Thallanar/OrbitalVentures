#include "Terrain/GroundClasses.h"

#include <algorithm>
#include <cmath>

namespace Terrain
{
	namespace
	{
		constexpr int BlackThreshold = 6; // soma dos três canais (de 0 a 765) até onde o pixel conta como sem dado

		float SrgbToLinear(float Value)
		{
			return Value <= 0.04045f ? Value / 12.92f : std::pow((Value + 0.055f) / 1.055f, 2.4f);
		}

		/** Filtro gaussiano separável, em um canal de Size × Size. */
		void Blur(std::vector<float>& Channel, int Size, double Sigma)
		{
			if (Sigma <= 0.0)
			{
				return;
			}
			const int Half = std::max(1, static_cast<int>(std::ceil(2.5 * Sigma)));
			std::vector<double> Kernel(2 * Half + 1);
			for (int Offset = -Half; Offset <= Half; ++Offset)
			{
				Kernel[Offset + Half] = std::exp(-0.5 * Offset * Offset / (Sigma * Sigma));
			}
			std::vector<float> Pass(Channel.size());
			for (int Pass2 = 0; Pass2 < 2; ++Pass2)
			{
				const std::vector<float>& Source = Pass2 == 0 ? Channel : Pass;
				std::vector<float>& Target = Pass2 == 0 ? Pass : Channel;
				std::vector<float> Copy = Source;
				for (int Y = 0; Y < Size; ++Y)
				{
					for (int X = 0; X < Size; ++X)
					{
						double Sum = 0.0;
						double Weight = 0.0;
						for (int Offset = -Half; Offset <= Half; ++Offset)
						{
							const int SX = Pass2 == 0 ? X + Offset : X;
							const int SY = Pass2 == 0 ? Y : Y + Offset;
							if (SX >= 0 && SX < Size && SY >= 0 && SY < Size)
							{
								Sum += Kernel[Offset + Half] * Copy[static_cast<size_t>(SY) * Size + SX];
								Weight += Kernel[Offset + Half];
							}
						}
						Target[static_cast<size_t>(Y) * Size + X] = static_cast<float>(Sum / Weight);
					}
				}
			}
		}
	}

	FGroundWeights ClassifyColor(float Red, float Green, float Blue)
	{
		const float Luminance = 0.2126f * Red + 0.7152f * Green + 0.0722f * Blue;
		const float GreenExcess = (Green - std::max(Red, Blue)) / std::max(Luminance, 0.01f);
		FGroundWeights Weights;
		Weights.Mato = std::clamp(GreenExcess * 4.0f, 0.0f, 1.0f);
		const float Bright = std::clamp((Luminance - 0.18f) * 8.0f, 0.0f, 1.0f);
		Weights.Areia = Bright * (1.0f - Weights.Mato);
		Weights.Terra = std::max(0.0f, 1.0f - Weights.Mato - Weights.Areia);
		return Weights;
	}

	std::vector<uint8_t> BuildGroundClassMap(const std::vector<uint8_t>& Rgb, int Width, int Height, int OutSize, double BlurPixels)
	{
		std::vector<uint8_t> Out;
		if (Width <= 0 || Height <= 0 || OutSize <= 0 || Rgb.size() < static_cast<size_t>(Width) * Height * 3)
		{
			return Out;
		}
		// Primeiro, a média da cor em cada bloco da saída (em linear); depois, a classificação dessa cor média.
		std::vector<float> Mato(static_cast<size_t>(OutSize) * OutSize);
		std::vector<float> Areia(Mato.size());
		std::vector<float> Terra(Mato.size());
		std::vector<float> Valid(Mato.size()); // 1 onde o bloco tem dado; 0 onde a foto é preta (fora do que foi visto)
		for (int OY = 0; OY < OutSize; ++OY)
		{
			const int Y0 = OY * Height / OutSize;
			const int Y1 = std::max(Y0 + 1, (OY + 1) * Height / OutSize);
			for (int OX = 0; OX < OutSize; ++OX)
			{
				const int X0 = OX * Width / OutSize;
				const int X1 = std::max(X0 + 1, (OX + 1) * Width / OutSize);
				double Sum[3] = {0.0, 0.0, 0.0};
				int Count = 0;
				for (int Y = Y0; Y < Y1; ++Y)
				{
					for (int X = X0; X < X1; ++X)
					{
						const size_t Pixel = (static_cast<size_t>(Y) * Width + X) * 3;
						// Preto puro é falta de dado (o Cesium recortado sob o mapa, na foto do entorno), e não terra.
						if (Rgb[Pixel] + Rgb[Pixel + 1] + Rgb[Pixel + 2] <= BlackThreshold)
						{
							continue;
						}
						for (int Channel = 0; Channel < 3; ++Channel)
						{
							Sum[Channel] += SrgbToLinear(Rgb[Pixel + Channel] / 255.0f);
						}
						++Count;
					}
				}
				const size_t Index = static_cast<size_t>(OY) * OutSize + OX;
				if (Count == 0)
				{
					continue; // sem dado: pesos e validade zero, preenchidos pelos vizinhos no desfoque
				}
				const FGroundWeights Weights = ClassifyColor(static_cast<float>(Sum[0] / Count), static_cast<float>(Sum[1] / Count), static_cast<float>(Sum[2] / Count));
				Mato[Index] = Weights.Mato;
				Areia[Index] = Weights.Areia;
				Terra[Index] = Weights.Terra;
				Valid[Index] = 1.0f;
			}
		}
		// Depois, a suavização de cada peso: as fronteiras entre os tipos de chão ficam macias. Os blocos sem dado não
		// entram na média (a divisão final pela soma dos pesos os descarta), e os que ficam longe de qualquer dado recebem
		// o tipo dos vizinhos: o desfoque é repetido, mais largo, até cobrir o buraco.
		Blur(Mato, OutSize, BlurPixels);
		Blur(Areia, OutSize, BlurPixels);
		Blur(Terra, OutSize, BlurPixels);
		Blur(Valid, OutSize, BlurPixels);
		for (double Wide = 4.0 * std::max(1.0, BlurPixels); Wide < OutSize; Wide *= 2.0)
		{
			bool bHoles = false;
			for (const float V : Valid)
			{
				bHoles |= V < 1e-3f;
			}
			if (!bHoles)
			{
				break;
			}
			std::vector<float> M = Mato, A = Areia, T = Terra, V = Valid;
			Blur(M, OutSize, Wide);
			Blur(A, OutSize, Wide);
			Blur(T, OutSize, Wide);
			Blur(V, OutSize, Wide);
			for (size_t Index = 0; Index < Valid.size(); ++Index)
			{
				if (Valid[Index] < 1e-3f && V[Index] > 1e-6f)
				{
					Mato[Index] = M[Index];
					Areia[Index] = A[Index];
					Terra[Index] = T[Index];
					Valid[Index] = V[Index];
				}
			}
		}

		Out.resize(static_cast<size_t>(OutSize) * OutSize * 4);
		for (size_t Index = 0; Index < Mato.size(); ++Index)
		{
			const float Total = std::max(1e-6f, Mato[Index] + Areia[Index] + Terra[Index]);
			Out[Index * 4 + 0] = static_cast<uint8_t>(std::lround(255.0f * Mato[Index] / Total));
			Out[Index * 4 + 1] = static_cast<uint8_t>(std::lround(255.0f * Areia[Index] / Total));
			Out[Index * 4 + 2] = static_cast<uint8_t>(std::lround(255.0f * Terra[Index] / Total));
			Out[Index * 4 + 3] = 255;
		}
		return Out;
	}
}
