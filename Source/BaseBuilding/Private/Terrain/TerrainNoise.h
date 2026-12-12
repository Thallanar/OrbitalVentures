#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

// O ruído das regras do terreno (o chão por regras e os ambientes da vegetação): o mesmo ruído nos dois, para o
// mesmo ponto e a mesma semente darem o mesmo valor. C++ puro, só dentro do módulo.
namespace Terrain
{
	namespace
	{
		inline double SmoothStep(double Edge0, double Edge1, double Value)
		{
			const double T = std::clamp((Value - Edge0) / (Edge1 - Edge0), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		/** O gradiente de um canto da grade de ruído: sorteado por um hash de inteiros, sempre o mesmo para a semente. */
		inline void Gradient(int64_t X, int64_t Y, uint32_t Seed, double& GX, double& GY)
		{
			uint64_t Hash = static_cast<uint64_t>(X) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64_t>(Y) * 0xC2B2AE3D27D4EB4Full ^ (static_cast<uint64_t>(Seed) * 0x165667B19E3779F9ull);
			Hash ^= Hash >> 29;
			Hash *= 0xBF58476D1CE4E5B9ull;
			Hash ^= Hash >> 32;
			const double Angle = (Hash & 0xFFFFFF) / double(0x1000000) * 6.283185307179586;
			GX = std::cos(Angle);
			GY = std::sin(Angle);
		}

		/** Ruído de gradiente (Perlin) de 0 a 1, com a transição de quinto grau. */
		inline double Noise(double X, double Y, uint32_t Seed)
		{
			const double FX = std::floor(X);
			const double FY = std::floor(Y);
			const int64_t IX = static_cast<int64_t>(FX);
			const int64_t IY = static_cast<int64_t>(FY);
			const double TX = X - FX;
			const double TY = Y - FY;
			auto Corner = [&](int DX, int DY)
			{
				double GX = 0.0, GY = 0.0;
				Gradient(IX + DX, IY + DY, Seed, GX, GY);
				return GX * (TX - DX) + GY * (TY - DY);
			};
			auto Fade = [](double T) { return T * T * T * (T * (T * 6.0 - 15.0) + 10.0); };
			const double U = Fade(TX);
			const double V = Fade(TY);
			const double Top = Corner(0, 0) + (Corner(1, 0) - Corner(0, 0)) * U;
			const double Bottom = Corner(0, 1) + (Corner(1, 1) - Corner(0, 1)) * U;
			return std::clamp(0.5 + 0.7 * (Top + (Bottom - Top) * V), 0.0, 1.0);
		}

		/** Três oitavas, cada uma girada, para as grades não se alinharem. Escala em metros. */
		inline double Fbm(double X, double Y, double Scale, uint32_t Seed)
		{
			const double A = X / Scale, B = Y / Scale;
			return 0.5 * Noise(A, B, Seed)
				+ 0.3 * Noise(0.8 * A - 0.6 * B + 17.0, 0.6 * A + 0.8 * B, Seed + 1) * 1.0
				+ 0.2 * Noise(2.2 * (0.28 * A - 0.96 * B) + 31.0, 2.2 * (0.96 * A + 0.28 * B), Seed + 2);
		}
	}
}
