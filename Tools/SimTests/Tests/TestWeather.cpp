#include <algorithm>
#include <cmath>
#include <string>

#include "TestHarness.h"

#include "Vehicle/PreflightReadout.h"
#include "Weather/Weather.h"

using namespace Weather;

namespace
{
	FSiteClimate Alcantara()
	{
		// O arquivo do sítio, lido a partir deste teste (Tools/SimTests/Tests -> raiz do repositório).
		std::string Root = __FILE__;
		Root = Root.substr(0, Root.find("Tools/SimTests"));
		FSiteClimate Climate;
		std::string Error;
		const bool bOk = LoadClimate(Root + "Data/Sites/Alcantara/clima.txt", Climate, &Error);
		if (!bOk)
		{
			std::printf("    %s\n", Error.c_str());
		}
		OV_CHECK(bOk);
		return Climate;
	}
	constexpr int MonthDays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
}

OV_TEST(WeatherCalendarCountsDays)
{
	OV_CHECK(FGameDate{0}.ToString() == "01/01/2026");
	OV_CHECK(FGameDate{58}.ToString() == "28/02/2026");
	OV_CHECK(FGameDate{59}.ToString() == "01/03/2026" && FGameDate{59}.Month() == 2);
	OV_CHECK(FGameDate{364}.ToString() == "31/12/2026");
	OV_CHECK(FGameDate{365}.ToString() == "01/01/2027" && FGameDate{365}.Year() == 2027);
	OV_CHECK(FGameDate{-1}.ToString() == "31/12/2025");
}

OV_TEST(WeatherReadsTheSiteClimate)
{
	const FSiteClimate C = Alcantara();
	OV_CHECK(C.Months[7].RainMm == 22.5 && C.Months[3].RainDays == 25.0);
	// No meio do mês vale o valor do mês; na virada, a média dos dois.
	OV_CHECK(std::abs(C.At(FGameDate{31 + 28 + 15}).RainMm - 435.0) < 15.0);
	OV_CHECK(std::abs(C.At(FGameDate{31 + 28 + 30}).TempC - 0.5 * (26.4 + 26.5)) < 0.1);
	FSiteClimate Bad;
	std::string Error;
	OV_CHECK(!ParseClimate("mes 1 chuva=245\n", Bad, &Error));
	OV_CHECK(!ParseClimate("mes 13 chuva=1\n", Bad, &Error) && Error.find("linha 1") == 0);
}

OV_TEST(WeatherMatchesTheClimateOverTheYears)
{
	const FSiteClimate C = Alcantara();
	FWeatherGenerator Generator(C, 42);
	const int Years = 30;
	double RainDays[12] = {}, RainMm[12] = {};
	int RainAfterRain = 0, RainyYesterday = 0, RainAfterDry = 0, DryYesterday = 0;
	for (int D = 0; D < 365 * Years; ++D)
	{
		const FDailyWeather& W = Generator.Day(D);
		const bool bRain = W.RainMm >= 1.0;
		RainDays[W.Date.Month()] += bRain ? 1.0 : 0.0;
		RainMm[W.Date.Month()] += W.RainMm;
		if (D > 0)
		{
			const bool bYesterday = Generator.Day(D - 1).RainMm >= 1.0;
			(bYesterday ? RainyYesterday : DryYesterday) += 1;
			(bYesterday ? RainAfterRain : RainAfterDry) += bRain ? 1 : 0;
		}
	}
	// Por mês, os dias de chuva e a chuva batem com o clima (a média do mês é interpolada com os vizinhos, e os
	// extremos do ano, março e outubro, ficam um pouco puxados para eles).
	for (int M = 0; M < 12; ++M)
	{
		const double Days = RainDays[M] / Years;
		OV_CHECK(std::abs(Days - C.Months[M].RainDays) < 3.0);
	}
	double YearRain = 0.0, ClimateYear = 0.0;
	for (int M = 0; M < 12; ++M)
	{
		YearRain += RainMm[M] / Years;
		ClimateYear += C.Months[M].RainMm;
	}
	OV_CHECK(std::abs(YearRain / ClimateYear - 1.0) < 0.1);
	// A estação chuvosa é chuvosa e a seca é seca.
	OV_CHECK(RainDays[3] / Years > 20.0 && RainDays[9] / Years < 4.0);
	// Persistência: chove mais depois de um dia de chuva.
	OV_CHECK(double(RainAfterRain) / RainyYesterday > double(RainAfterDry) / DryYesterday + 0.2);
	// A mesma semente dá o mesmo tempo; outra, outro.
	FWeatherGenerator Same(C, 42), Other(C, 43);
	int Different = 0;
	for (int D = 0; D < 200; ++D)
	{
		OV_CHECK(Same.Day(D).RainMm == Generator.Day(D).RainMm && Same.Day(D).WindMs == Generator.Day(D).WindMs);
		Different += Other.Day(D).RainMm != Generator.Day(D).RainMm ? 1 : 0;
	}
	OV_CHECK(Different > 20);
}

OV_TEST(WeatherForecastLosesCertaintyWithLead)
{
	const FSiteClimate C = Alcantara();
	FWeatherGenerator Generator(C, 7);
	// No mesmo dia, a previsão acerta a chuva quase sempre; a dez dias, ela fica perto da média do mês.
	int Hits = 0, Total = 0;
	double Spread0 = 0.0, Spread5 = 0.0, FarError = 0.0;
	for (int D = 400; D < 1100; ++D)
	{
		const FForecast Now = MakeForecast(Generator, D, D);
		const bool bRain = Generator.Day(D).RainMm >= 1.0;
		Hits += (Now.RainChance > 0.5) == bRain ? 1 : 0;
		++Total;
		Spread0 = Now.WindSpreadMs;
		Spread5 = MakeForecast(Generator, D - 5, D).WindSpreadMs;
		const FForecast Far = MakeForecast(Generator, D - 10, D);
		FarError += std::abs(Far.RainChance - std::clamp(C.At(Generator.Day(D).Date).RainDays / MonthDays[Generator.Day(D).Date.Month()], 0.0, 1.0));
	}
	OV_CHECK(double(Hits) / Total > 0.9);
	OV_CHECK(Spread5 > Spread0 * 3.0);
	OV_CHECK(FarError / Total < 0.12);
	// A mesma previsão olhada de novo não muda.
	OV_CHECK(MakeForecast(Generator, 500, 503).RainChance == MakeForecast(Generator, 500, 503).RainChance);
}

OV_TEST(WeatherLaunchRulesAndChances)
{
	FDailyWeather Calm;
	Calm.WindMs = 4.0;
	Calm.GustMs = 6.0;
	Calm.UpperWindMs = 15.0;
	const FLaunchWeatherLimits Limits;
	OV_CHECK(EvaluateLaunchWeather(Calm, Limits).bGo);
	FDailyWeather Storm = Calm;
	Storm.bThunder = true;
	Storm.CeilingM = 500.0;
	Storm.GustMs = 25.0;
	const FLaunchWeatherVerdict V = EvaluateLaunchWeather(Storm, Limits);
	OV_CHECK(!V.bGo && V.Reasons.size() == 3);
	// Na estiagem, a chance de lançar é bem maior que nas chuvas.
	const FSiteClimate C = Alcantara();
	FWeatherGenerator Generator(C, 3);
	double Dry = 0.0, Wet = 0.0;
	for (int Y = 0; Y < 5; ++Y)
	{
		for (int D = 0; D < 20; ++D)
		{
			const int Oct = 365 * Y + 273 + D, Apr = 365 * Y + 90 + D;
			Dry += LaunchChance(MakeForecast(Generator, Oct - 3, Oct), Limits) / 100.0;
			Wet += LaunchChance(MakeForecast(Generator, Apr - 3, Apr), Limits) / 100.0;
		}
	}
	OV_CHECK(Dry > 0.7 && Wet < 0.4);
}

OV_TEST(WeatherWindProfileByAltitude)
{
	FWindProfile Profile;
	Profile.SurfaceMs = 5.0;
	Profile.SurfaceFromDeg = 90.0;  // de leste: o ar vai para o oeste
	Profile.UpperMs = 20.0;
	Profile.UpperFromDeg = 90.0;
	double E = 0.0, N = 0.0;
	Profile.At(0.0, E, N);
	OV_CHECK(std::abs(E + 5.0) < 1e-9 && std::abs(N) < 1e-9);
	Profile.At(12000.0, E, N);
	OV_CHECK(std::abs(E + 20.0) < 1e-9);
	Profile.At(30000.0, E, N);
	OV_CHECK(std::abs(E) < 1e-12 && std::abs(N) < 1e-12);
	OV_CHECK(FWindProfile().IsCalm());
}

OV_TEST(WeatherSeasonsDryAndGreen)
{
	const FSiteClimate C = Alcantara();
	OV_CHECK(SeasonalLush(C, FGameDate{31 + 28 + 31 + 15}) > 0.15);   // abril: verde
	OV_CHECK(SeasonalLush(C, FGameDate{273 + 15}) < -0.25);           // outubro: seco
}

OV_TEST(WeatherPanelForThePreflightScreen)
{
	const FSiteClimate C = Alcantara();
	FWeatherGenerator Generator(C, 11);
	std::vector<FForecast> Days;
	for (int K = 0; K < 4; ++K)
	{
		Days.push_back(MakeForecast(Generator, 280, 280 + K));
	}
	const Vehicle::FReadoutPanel Panel = Vehicle::BuildWeatherPanel(Days, FLaunchWeatherLimits());
	OV_CHECK(Panel.Title == "TEMPO · CHANCE DE LANÇAR" && Panel.Lines.size() == 4);
	OV_CHECK(Panel.Lines[0].Label.rfind("Hoje 08/10", 0) == 0);
	OV_CHECK(Panel.Lines[1].Label.rfind("09/10", 0) == 0);
	OV_CHECK(Panel.Lines[0].Value.back() == '%' && Panel.Lines[0].Fraction >= 0.0 && Panel.Lines[0].Fraction <= 1.0);
	OV_CHECK(DescribeDay(Generator.Day(280)).rfind("08/10 · ", 0) == 0);
}

OV_TEST(WeatherRainLookStormMuchHeavier)
{
	FDailyWeather Dry;
	OV_CHECK(RainAtGround(Dry).Intensity == 0.0);
	FDailyWeather Rain;
	Rain.RainMm = 15.0;
	Rain.WindMs = 4.0;
	Rain.GustMs = 6.0;
	Rain.WindFromDeg = 90.0;  // de leste: a chuva vai para o oeste
	FDailyWeather Storm = Rain;
	Storm.RainMm = 40.0;
	Storm.bThunder = true;
	Storm.GustMs = 16.0;
	const FRainLook R = RainAtGround(Rain), S = RainAtGround(Storm);
	OV_CHECK(R.Intensity > 0.2 && R.Intensity < 0.4);
	OV_CHECK(S.Intensity > 0.9 && S.Intensity <= 1.0);
	// Mesmo a chuva mais forte sem trovoada fica abaixo do temporal mais fraco.
	FDailyWeather Flood = Rain;
	Flood.RainMm = 500.0;
	FDailyWeather Weak = Storm;
	Weak.RainMm = 1.0;
	OV_CHECK(RainAtGround(Flood).Intensity < RainAtGround(Weak).Intensity);
	// As gotas do temporal caem mais rápido, e o vento dele (com as rajadas) é mais forte.
	OV_CHECK(S.FallMs > R.FallMs && R.FallMs > 5.0 && S.FallMs < 10.0);
	OV_CHECK(R.WindEastMs < -3.0 && std::abs(R.WindNorthMs) < 1e-9);
	OV_CHECK(S.WindEastMs < -9.0);
}

OV_TEST(WeatherFogOnlyWhereTheClimateHasIt)
{
	// Alcântara não tem nevoeiro nos dados: em dez anos, nenhum dia de nevoeiro.
	const FSiteClimate C = Alcantara();
	FWeatherGenerator Dry(C, 5);
	int AlcantaraFog = 0;
	for (int D = 0; D < 3650; ++D)
	{
		AlcantaraFog += Dry.Day(D).Sky == ESky::Fog ? 1 : 0;
	}
	OV_CHECK(AlcantaraFog == 0 && MakeForecast(Dry, 100, 101).FogChance == 0.0);

	// Um sítio com 6 dias de nevoeiro por mês: a frequência bate, e o dia de nevoeiro tem o teto no chão e pouco vento.
	FSiteClimate Foggy = C;
	for (FMonthClimate& M : Foggy.Months)
	{
		M.FogDays = 6.0;
	}
	FWeatherGenerator Generator(Foggy, 5);
	int FogDays = 0;
	bool bLowCeiling = true;
	for (int D = 0; D < 3650; ++D)
	{
		const FDailyWeather& W = Generator.Day(D);
		if (W.Sky == ESky::Fog)
		{
			++FogDays;
			bLowCeiling = bLowCeiling && W.CeilingM <= 200.0 && W.RainMm < 1.0;
		}
	}
	const double PerMonth = FogDays / 120.0;
	OV_CHECK(PerMonth > 5.0 && PerMonth < 7.0 && bLowCeiling);
	// Ele impede o lançamento pelo teto, e a previsão do dia o vê.
	int Day = 0;
	while (Generator.Day(Day).Sky != ESky::Fog)
	{
		++Day;
	}
	const FLaunchWeatherVerdict V = EvaluateLaunchWeather(Generator.Day(Day), FLaunchWeatherLimits());
	OV_CHECK(!V.bGo && V.Reasons[0].rfind("Teto baixo", 0) == 0);
	OV_CHECK(MakeForecast(Generator, Day, Day).FogChance > 0.7);
	OV_CHECK(std::string(SkyName(ESky::Fog)) == "Nevoeiro");
	// O arquivo aceita a chave opcional.
	FSiteClimate Parsed;
	std::string Text;
	for (int M = 1; M <= 12; ++M)
	{
		Text += "mes " + std::to_string(M) + " chuva=10 dias=2 temp=20 nuvens=0.5 vento=3 de=90 trovoada=0 alto=10 alto_de=90"
			+ (M == 7 ? " nevoeiro=8" : "") + "\n";
	}
	std::string Error;
	OV_CHECK(ParseClimate(Text, Parsed, &Error) && Parsed.Months[6].FogDays == 8.0 && Parsed.Months[0].FogDays == 0.0);
}
