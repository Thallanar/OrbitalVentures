#include "Weather/Weather.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <map>
#include <sstream>

namespace Weather
{
	namespace
	{
		constexpr int MonthDays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
		constexpr double Pi = 3.14159265358979323846;
		// A persistência da chuva: a chance de chover depois de um dia de chuva sobe esta fração do que falta até 1. Com a
		// cadeia montada assim, a fração de dias de chuva no longo prazo continua a do clima.
		constexpr double RainPersistence = 0.4;
		// O quanto o vento de um dia lembra o do dia anterior (os sistemas de tempo duram alguns dias).
		constexpr double WindMemory = 0.5;
		// A previsão perde metade da habilidade a cada ForecastHalfLife dias: depois disso, ela pende para a média do mês.
		constexpr double ForecastHalfLife = 2.5;

		int DayOfYearOf(int Day)
		{
			return ((Day % 365) + 365) % 365;
		}

		double SmoothStep(double Edge0, double Edge1, double X)
		{
			const double T = std::clamp((X - Edge0) / (Edge1 - Edge0), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		/** O vento em componentes (para onde o ar vai), a partir da velocidade e de onde ele vem. */
		void ToVector(double Speed, double FromDeg, double& East, double& North)
		{
			const double A = FromDeg * Pi / 180.0;
			East = -Speed * std::sin(A);
			North = -Speed * std::cos(A);
		}

		double WrapDegrees(double Deg)
		{
			Deg = std::fmod(Deg, 360.0);
			return Deg < 0.0 ? Deg + 360.0 : Deg;
		}

		/** A função de distribuição da normal padrão. */
		double NormalCdf(double X)
		{
			return 0.5 * std::erfc(-X / std::sqrt(2.0));
		}
	}

	int FGameDate::Year() const
	{
		return 2026 + static_cast<int>(std::floor(Day / 365.0));
	}

	int FGameDate::Month() const
	{
		int Remaining = DayOfYearOf(Day);
		for (int M = 0; M < 12; ++M)
		{
			if (Remaining < MonthDays[M])
			{
				return M;
			}
			Remaining -= MonthDays[M];
		}
		return 11;
	}

	int FGameDate::DayOfMonth() const
	{
		int Remaining = DayOfYearOf(Day);
		for (int M = 0; M < 12; ++M)
		{
			if (Remaining < MonthDays[M])
			{
				return Remaining + 1;
			}
			Remaining -= MonthDays[M];
		}
		return 31;
	}

	int FGameDate::DayOfYear() const
	{
		return DayOfYearOf(Day);
	}

	double FGameDate::MonthFraction() const
	{
		return (DayOfMonth() - 0.5) / MonthDays[Month()];
	}

	std::string FGameDate::ToString() const
	{
		char Buffer[32];
		std::snprintf(Buffer, sizeof(Buffer), "%02d/%02d/%04d", DayOfMonth(), Month() + 1, Year());
		return Buffer;
	}

	FMonthClimate FSiteClimate::At(const FGameDate& Date) const
	{
		// O valor de cada mês vale no meio dele; entre dois meios, a mistura é linear (as direções, pelo vetor).
		const int M = Date.Month();
		const double F = Date.MonthFraction();
		const int Other = F < 0.5 ? (M + 11) % 12 : (M + 1) % 12;
		const double T = F < 0.5 ? 0.5 - F : F - 0.5;  // de 0 (no meio do mês) a 0,5 (na virada)
		const FMonthClimate& A = Months[M];
		const FMonthClimate& B = Months[Other];
		const auto Mix = [T](double X, double Y) { return X + (Y - X) * T; };
		const auto MixDir = [T](double FromA, double FromB)
		{
			double EA, NA, EB, NB;
			ToVector(1.0, FromA, EA, NA);
			ToVector(1.0, FromB, EB, NB);
			const double E = EA + (EB - EA) * T, N = NA + (NB - NA) * T;
			return WrapDegrees(std::atan2(-E, -N) * 180.0 / Pi);
		};
		FMonthClimate Out;
		// A chuva e os dias de chuva por dia do mês, para meses de tamanhos diferentes se misturarem certo.
		const double DaysA = MonthDays[M], DaysB = MonthDays[Other];
		Out.RainMm = Mix(A.RainMm / DaysA, B.RainMm / DaysB) * DaysA;
		Out.RainDays = Mix(A.RainDays / DaysA, B.RainDays / DaysB) * DaysA;
		Out.ThunderDays = Mix(A.ThunderDays / DaysA, B.ThunderDays / DaysB) * DaysA;
		Out.FogDays = Mix(A.FogDays / DaysA, B.FogDays / DaysB) * DaysA;
		Out.TempC = Mix(A.TempC, B.TempC);
		Out.Cloud = Mix(A.Cloud, B.Cloud);
		Out.WindMs = Mix(A.WindMs, B.WindMs);
		Out.WindFromDeg = MixDir(A.WindFromDeg, B.WindFromDeg);
		Out.UpperWindMs = Mix(A.UpperWindMs, B.UpperWindMs);
		Out.UpperFromDeg = MixDir(A.UpperFromDeg, B.UpperFromDeg);
		return Out;
	}

	bool ParseClimate(const std::string& Text, FSiteClimate& Out, std::string* Error)
	{
		std::istringstream Stream(Text);
		std::string Line;
		bool Seen[12] = {};
		int LineNumber = 0;
		const auto Fail = [Error, &LineNumber](const std::string& Why)
		{
			if (Error)
			{
				*Error = "linha " + std::to_string(LineNumber) + ": " + Why;
			}
			return false;
		};
		while (std::getline(Stream, Line))
		{
			++LineNumber;
			const size_t Comment = Line.find('#');
			if (Comment != std::string::npos)
			{
				Line.erase(Comment);
			}
			std::istringstream Words(Line);
			std::string Kind;
			if (!(Words >> Kind))
			{
				continue;
			}
			if (Kind != "mes")
			{
				return Fail("declaração desconhecida: " + Kind);
			}
			int Month = 0;
			if (!(Words >> Month) || Month < 1 || Month > 12)
			{
				return Fail("mes <1 a 12> chave=valor ...");
			}
			FMonthClimate& M = Out.Months[Month - 1];
			const std::map<std::string, double*> Keys = {{"chuva", &M.RainMm}, {"dias", &M.RainDays}, {"temp", &M.TempC},
				{"nuvens", &M.Cloud}, {"vento", &M.WindMs}, {"de", &M.WindFromDeg}, {"trovoada", &M.ThunderDays},
				{"alto", &M.UpperWindMs}, {"alto_de", &M.UpperFromDeg}};
			// As chaves que um sítio pode omitir: sem nevoeiro=, o sítio não tem nevoeiro.
			const std::map<std::string, double*> Optional = {{"nevoeiro", &M.FogDays}};
			std::string Token;
			size_t Found = 0;
			while (Words >> Token)
			{
				const size_t Equal = Token.find('=');
				const std::string Name = Equal == std::string::npos ? std::string() : Token.substr(0, Equal);
				const auto Key = Keys.find(Name);
				const auto Extra = Optional.find(Name);
				if (Key == Keys.end() && Extra == Optional.end())
				{
					return Fail("chave desconhecida: " + Token);
				}
				char* End = nullptr;
				const std::string Value = Token.substr(Equal + 1);
				*(Key != Keys.end() ? Key->second : Extra->second) = std::strtod(Value.c_str(), &End);
				if (Value.empty() || *End != '\0')
				{
					return Fail("número inválido: " + Token);
				}
				Found += Key != Keys.end() ? 1 : 0;
			}
			if (Found != Keys.size())
			{
				return Fail("o mês " + std::to_string(Month) + " precisa das " + std::to_string(Keys.size()) + " chaves");
			}
			Seen[Month - 1] = true;
		}
		for (int M = 0; M < 12; ++M)
		{
			if (!Seen[M])
			{
				LineNumber = 0;
				return Fail("falta o mês " + std::to_string(M + 1));
			}
		}
		return true;
	}

	bool LoadClimate(const std::string& Path, FSiteClimate& Out, std::string* Error)
	{
		std::ifstream File(Path);
		if (!File)
		{
			if (Error)
			{
				*Error = "nao abriu " + Path;
			}
			return false;
		}
		std::stringstream Text;
		Text << File.rdbuf();
		return ParseClimate(Text.str(), Out, Error);
	}

	double Random01(uint32_t Seed, int Day, uint32_t Channel)
	{
		// splitmix64 sobre a semente, o dia e o canal: o mesmo número sempre, sem guardar estado.
		uint64_t X = (static_cast<uint64_t>(Seed) << 32) ^ (static_cast<uint64_t>(static_cast<uint32_t>(Day)) * 0x9E3779B97F4A7C15ull)
			^ (static_cast<uint64_t>(Channel) * 0xD1B54A32D192ED03ull);
		X += 0x9E3779B97F4A7C15ull;
		X = (X ^ (X >> 30)) * 0xBF58476D1CE4E5B9ull;
		X = (X ^ (X >> 27)) * 0x94D049BB133111EBull;
		X ^= X >> 31;
		return (X >> 11) * (1.0 / 9007199254740992.0);
	}

	FWeatherGenerator::FWeatherGenerator(FSiteClimate InClimate, uint32_t InSeed)
		: Climate(std::move(InClimate)), Seed(InSeed)
	{
	}

	const FDailyWeather& FWeatherGenerator::Day(int DayIndex)
	{
		DayIndex = std::max(DayIndex, 0);
		while (static_cast<int>(Days.size()) <= DayIndex)
		{
			const int D = static_cast<int>(Days.size());
			const FDailyWeather* Yesterday = Days.empty() ? nullptr : &Days.back();
			FDailyWeather W;
			W.Date.Day = D;
			const FMonthClimate M = Climate.At(W.Date);
			const double MonthLength = MonthDays[W.Date.Month()];
			const auto R = [this, D](uint32_t Channel) { return Random01(Seed, D, Channel); };

			// A chuva: uma cadeia de dois estados (chove ou não), com a persistência, que mantém a fração do clima.
			const double P = std::clamp(M.RainDays / MonthLength, 0.0, 0.98);
			const bool bRainedYesterday = Yesterday && Yesterday->RainMm >= 1.0;
			const double Chance = bRainedYesterday ? P + RainPersistence * (1.0 - P) : P * (1.0 - RainPersistence);
			const bool bRain = R(1) < Chance;
			if (bRain)
			{
				// A quantidade: exponencial em volta da média dos dias de chuva, pelo menos 1 mm.
				const double Mean = M.RainMm / std::max(M.RainDays, 0.5);
				W.RainMm = std::max(1.0, -Mean * std::log(std::max(R(2), 1e-6)));
				W.bThunder = R(3) < std::clamp(M.ThunderDays / std::max(M.RainDays, 0.5), 0.0, 1.0);
				W.Cloud = 0.75 + 0.25 * R(4);
			}
			else
			{
				// Nos dias sem chuva, a nebulosidade que falta para a média do mês dar a do clima.
				const double DryCloud = std::clamp((M.Cloud * MonthLength - 0.875 * M.RainDays) / std::max(MonthLength - M.RainDays, 1.0), 0.05, 0.85);
				W.Cloud = std::clamp(DryCloud + 0.6 * (R(4) - 0.5), 0.0, 0.9);
			}
			W.Sky = W.bThunder ? ESky::Storm : bRain ? ESky::Rain : W.Cloud > 0.75 ? ESky::Overcast
				: W.Cloud > 0.3 ? ESky::PartlyCloudy : ESky::Clear;

			// O vento: em volta da média do mês, lembrando o de ontem; a trovoada traz rajadas.
			const double Fresh = M.WindMs * (0.55 + 0.9 * R(5));
			W.WindMs = Yesterday ? WindMemory * Yesterday->WindMs * (M.WindMs / std::max(Climate.At(Yesterday->Date).WindMs, 0.1))
				+ (1.0 - WindMemory) * Fresh : Fresh;
			W.GustMs = W.WindMs * (1.35 + 0.35 * R(6)) + (W.bThunder ? 8.0 + 8.0 * R(7) : 0.0);
			W.WindFromDeg = WrapDegrees(M.WindFromDeg + 50.0 * (R(8) - 0.5));
			const double FreshUpper = M.UpperWindMs * (0.45 + 1.1 * R(9));
			W.UpperWindMs = Yesterday ? WindMemory * Yesterday->UpperWindMs + (1.0 - WindMemory) * FreshUpper : FreshUpper;
			W.UpperFromDeg = WrapDegrees(M.UpperFromDeg + 80.0 * (R(10) - 0.5));

			// O teto: baixo na chuva, alto com o céu aberto.
			const double U = R(11);
			W.CeilingM = W.Sky == ESky::Storm ? 300.0 + 600.0 * U : W.Sky == ESky::Rain ? 400.0 + 1000.0 * U
				: W.Sky == ESky::Overcast ? 900.0 + 1800.0 * U : W.Sky == ESky::PartlyCloudy ? 1500.0 + 2500.0 * U : 10000.0;

			// O nevoeiro: num dia sem chuva, na fração do clima (os dias de nevoeiro entre os dias secos do mês). Ele vem
			// com o ar parado: o teto vai ao chão e o vento cai. Os canais 12 e 13 são só dele, e um sítio sem nevoeiro
			// sorteia os mesmos dias de antes.
			if (!bRain && M.FogDays > 0.0 && R(12) < std::clamp(M.FogDays / std::max(MonthLength - M.RainDays, 1.0), 0.0, 1.0))
			{
				W.Sky = ESky::Fog;
				W.Cloud = std::max(W.Cloud, 0.9);
				W.CeilingM = 30.0 + 170.0 * R(13);
				W.WindMs *= 0.4;
				W.GustMs *= 0.4;
			}
			Days.push_back(W);
		}
		return Days[static_cast<size_t>(DayIndex)];
	}

	FForecast MakeForecast(FWeatherGenerator& Generator, int Today, int TargetDay)
	{
		const FDailyWeather Truth = Generator.Day(TargetDay);
		FForecast F;
		F.Date = Truth.Date;
		F.LeadDays = std::max(TargetDay - Today, 0);
		const double Skill = std::pow(0.5, F.LeadDays / ForecastHalfLife);
		const FMonthClimate M = Generator.GetClimate().At(Truth.Date);
		const double MonthLength = MonthDays[Truth.Date.Month()];
		// O erro de cada previsão: sorteado pelo dia previsto e pela antecedência, fixo.
		const uint32_t Seed = Generator.GetSeed() ^ 0x5EEDF00Du;
		const auto Noise = [Seed, &F, TargetDay](uint32_t Channel) { return Random01(Seed, TargetDay * 64 + F.LeadDays, Channel) - 0.5; };
		const double ClimateRain = std::clamp(M.RainDays / MonthLength, 0.0, 1.0);
		const double ClimateThunder = std::clamp(M.ThunderDays / MonthLength, 0.0, 1.0);
		const double TruthRain = Truth.RainMm >= 1.0 ? 1.0 : 0.0;
		const double TruthThunder = Truth.bThunder ? 1.0 : 0.0;
		const double ClimateFog = std::clamp(M.FogDays / MonthLength, 0.0, 1.0);
		const double TruthFog = Truth.Sky == ESky::Fog ? 1.0 : 0.0;
		// Mesmo no dia, a previsão não é perfeita: 90% de habilidade, no máximo.
		const double S = 0.9 * Skill;
		F.RainChance = std::clamp(S * TruthRain + (1.0 - S) * ClimateRain + 0.3 * (1.0 - S) * Noise(1), 0.02, 0.98);
		F.ThunderChance = std::clamp(S * TruthThunder + (1.0 - S) * ClimateThunder + 0.2 * (1.0 - S) * Noise(2), 0.0, 0.95);
		F.FogChance = ClimateFog <= 0.0 && TruthFog <= 0.0 ? 0.0
			: std::clamp(S * TruthFog + (1.0 - S) * ClimateFog + 0.2 * (1.0 - S) * Noise(6), 0.0, 0.95);
		F.WindSpreadMs = 0.8 + 1.2 * F.LeadDays;
		F.WindMs = std::max(0.0, S * Truth.WindMs + (1.0 - S) * M.WindMs + F.WindSpreadMs * Noise(3));
		F.GustMs = F.WindMs * 1.5 + 8.0 * F.ThunderChance;
		F.UpperSpreadMs = 3.0 + 4.0 * F.LeadDays;
		F.UpperWindMs = std::max(0.0, S * Truth.UpperWindMs + (1.0 - S) * M.UpperWindMs + F.UpperSpreadMs * Noise(4));
		F.Cloud = std::clamp(S * Truth.Cloud + (1.0 - S) * M.Cloud + 0.3 * (1.0 - S) * Noise(5), 0.0, 1.0);
		return F;
	}

	FLaunchWeatherVerdict EvaluateLaunchWeather(const FDailyWeather& W, const FLaunchWeatherLimits& L)
	{
		FLaunchWeatherVerdict V;
		char Buffer[160];
		const auto Add = [&V, &Buffer]() { V.Reasons.push_back(Buffer); V.bGo = false; };
		if (W.WindMs > L.MaxSurfaceWindMs)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Vento na plataforma: %.1f m/s (limite %.0f)", W.WindMs, L.MaxSurfaceWindMs);
			Add();
		}
		if (W.GustMs > L.MaxGustMs)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Rajadas: %.1f m/s (limite %.0f)", W.GustMs, L.MaxGustMs);
			Add();
		}
		if (W.UpperWindMs > L.MaxUpperWindMs)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Vento em altitude: %.1f m/s (limite %.0f)", W.UpperWindMs, L.MaxUpperWindMs);
			Add();
		}
		if (L.bNoThunder && W.bThunder)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Trovoada perto da base");
			Add();
		}
		if (W.CeilingM < L.MinCeilingM)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Teto baixo: %.0f m (mínimo %.0f)", W.CeilingM, L.MinCeilingM);
			Add();
		}
		if (W.RainMm > L.MaxRainMm)
		{
			std::snprintf(Buffer, sizeof(Buffer), "Chuva forte: %.0f mm", W.RainMm);
			Add();
		}
		return V;
	}

	double LaunchChance(const FForecast& F, const FLaunchWeatherLimits& L)
	{
		// As regras como chances independentes: o vento pela margem da previsão (uma normal), a chuva e a trovoada
		// pelas chances delas (um dia de chuva quase sempre tem o teto abaixo do mínimo, e um de nevoeiro, sempre).
		const double WindOk = NormalCdf((L.MaxSurfaceWindMs - F.WindMs) / std::max(F.WindSpreadMs, 0.1));
		const double GustOk = NormalCdf((L.MaxGustMs - F.GustMs) / std::max(1.5 * F.WindSpreadMs, 0.1));
		const double UpperOk = NormalCdf((L.MaxUpperWindMs - F.UpperWindMs) / std::max(F.UpperSpreadMs, 0.1));
		const double SkyOk = (1.0 - 0.85 * F.RainChance) * (L.bNoThunder ? 1.0 - F.ThunderChance : 1.0) * (1.0 - F.FogChance);
		return std::clamp(WindOk * GustOk * UpperOk * SkyOk, 0.0, 1.0);
	}

	FWindProfile FWindProfile::FromWeather(const FDailyWeather& W)
	{
		FWindProfile P;
		P.SurfaceMs = W.WindMs;
		P.SurfaceFromDeg = W.WindFromDeg;
		P.UpperMs = W.UpperWindMs;
		P.UpperFromDeg = W.UpperFromDeg;
		return P;
	}

	void FWindProfile::At(double Altitude, double& East, double& North) const
	{
		double SE, SN, UE, UN;
		ToVector(SurfaceMs, SurfaceFromDeg, SE, SN);
		ToVector(UpperMs, UpperFromDeg, UE, UN);
		const double Up = SmoothStep(1000.0, 12000.0, Altitude);
		const double Fade = 1.0 - SmoothStep(12000.0, 25000.0, Altitude);
		East = (SE + (UE - SE) * Up) * Fade;
		North = (SN + (UN - SN) * Up) * Fade;
	}

	double SeasonalLush(const FSiteClimate& Climate, const FGameDate& Date)
	{
		// A chuva dos últimos dois meses (a de hoje pesa mais), contra a média do ano: o mato responde à chuva com atraso.
		double AnnualMonthly = 0.0;
		for (const FMonthClimate& M : Climate.Months)
		{
			AnnualMonthly += M.RainMm / 12.0;
		}
		if (AnnualMonthly <= 0.0)
		{
			return 0.0;
		}
		const double Recent = 0.5 * Climate.At(Date).RainMm + 0.3 * Climate.At(FGameDate{Date.Day - 30}).RainMm
			+ 0.2 * Climate.At(FGameDate{Date.Day - 60}).RainMm;
		return std::clamp(0.3 * (Recent / AnnualMonthly - 1.0), -0.4, 0.25);
	}

	FRainLook RainAtGround(const FDailyWeather& W)
	{
		FRainLook Look;
		if (W.RainMm < 1.0)
		{
			return Look;
		}
		// 15 mm de chuva comum dão 0,29; 40 mm de temporal, 0,97.
		Look.Intensity = W.bThunder ? std::clamp(0.7 + W.RainMm / 150.0, 0.7, 1.0) : std::clamp(0.04 + W.RainMm / 60.0, 0.04, 0.6);
		Look.FallMs = 5.0 + 4.5 * Look.Intensity;
		FWindProfile Profile = FWindProfile::FromWeather(W);
		if (W.bThunder)
		{
			Profile.SurfaceMs = 0.5 * (W.WindMs + std::max(W.GustMs, W.WindMs));
		}
		Profile.At(10.0, Look.WindEastMs, Look.WindNorthMs);
		return Look;
	}

	const char* SkyName(ESky Sky)
	{
		switch (Sky)
		{
		case ESky::Clear: return "Céu limpo";
		case ESky::PartlyCloudy: return "Poucas nuvens";
		case ESky::Overcast: return "Nublado";
		case ESky::Rain: return "Chuva";
		case ESky::Storm: return "Temporal";
		case ESky::Fog: return "Nevoeiro";
		}
		return "";
	}

	std::string DescribeDay(const FDailyWeather& W)
	{
		// De onde o vento vem, nos oito rumos.
		static const char* Rumos[8] = {"norte", "nordeste", "leste", "sudeste", "sul", "sudoeste", "oeste", "noroeste"};
		const int Rumo = static_cast<int>(std::lround(W.WindFromDeg / 45.0)) % 8;
		char Buffer[160];
		std::snprintf(Buffer, sizeof(Buffer), "%s · %s · %.0f m/s de %s", W.Date.ToString().substr(0, 5).c_str(), SkyName(W.Sky),
			W.WindMs, Rumos[Rumo]);
		return Buffer;
	}
}
