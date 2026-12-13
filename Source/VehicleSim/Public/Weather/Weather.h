#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "Vehicle/VehicleSimApi.h"

// O clima e o tempo: a data do jogo, o clima de cada sítio (as médias de cada mês, um dado fixo), o tempo de cada dia
// (sorteado a partir do clima, sempre o mesmo para a mesma partida), a previsão (com probabilidades, menos certa quanto
// mais longe), as regras de tempo de um lançamento e o vento por altitude que o voo sente. C++ puro, testado fora do
// motor; a Unreal só mostra.
namespace Weather
{
	/** A data do jogo: dias desde 1º de janeiro de 2026 (dia 0), num calendário de 365 dias (sem anos bissextos). */
	struct VEHICLESIM_API FGameDate
	{
		int Day = 0;

		int Year() const;
		/** 0 = janeiro ... 11 = dezembro. */
		int Month() const;
		/** 1 a 31. */
		int DayOfMonth() const;
		int DayOfYear() const;
		/** A fração do mês já passada, de 0 a 1 (para as estações mudarem aos poucos). */
		double MonthFraction() const;
		/** "15/03/2026". */
		std::string ToString() const;
	};

	/** As médias de um mês no sítio. */
	struct FMonthClimate
	{
		double RainMm = 0.0;          // chuva do mês (mm)
		double RainDays = 0.0;        // dias com chuva (≥ 1 mm)
		double TempC = 26.0;          // temperatura média (°C)
		double Cloud = 0.5;           // nebulosidade média (0 a 1)
		double WindMs = 3.0;          // vento médio na superfície (m/s)
		double WindFromDeg = 90.0;    // de onde ele vem (graus, 0 = norte, 90 = leste)
		double ThunderDays = 0.0;     // dias com trovoada
		double UpperWindMs = 10.0;    // vento médio a 12 km (m/s)
		double UpperFromDeg = 90.0;
		double FogDays = 0.0;         // dias de nevoeiro (opcional no arquivo; zero onde não há, como em Alcântara)
	};

	/** O clima de um sítio: as médias dos doze meses (Data/Sites/<sítio>/clima.txt). */
	struct VEHICLESIM_API FSiteClimate
	{
		std::array<FMonthClimate, 12> Months;
		/** O mês com a interpolação para o meio do mês: as médias andam suaves de um mês para o outro. */
		FMonthClimate At(const FGameDate& Date) const;
	};

	/** Lê o clima de um texto (o formato do clima.txt). Falso, com o motivo em Error, se faltar algo. */
	VEHICLESIM_API bool ParseClimate(const std::string& Text, FSiteClimate& Out, std::string* Error = nullptr);
	VEHICLESIM_API bool LoadClimate(const std::string& Path, FSiteClimate& Out, std::string* Error = nullptr);

	enum class ESky : uint8_t
	{
		Clear,        // céu limpo
		PartlyCloudy, // parcialmente nublado
		Overcast,     // nublado
		Rain,         // chuva
		Storm,        // temporal, com trovoada
		Fog,          // nevoeiro: o teto no chão, pouco vento
	};

	/** O tempo de um dia no sítio. */
	struct FDailyWeather
	{
		FGameDate Date;
		ESky Sky = ESky::Clear;
		double Cloud = 0.0;           // cobertura de nuvens (0 a 1)
		double RainMm = 0.0;          // chuva do dia (mm)
		double WindMs = 0.0;          // vento médio na superfície (m/s)
		double GustMs = 0.0;          // rajada máxima (m/s)
		double WindFromDeg = 90.0;
		double UpperWindMs = 0.0;     // vento a 12 km (m/s)
		double UpperFromDeg = 90.0;
		double CeilingM = 10000.0;    // a base das nuvens (m)
		bool bThunder = false;        // trovoada no dia
	};

	/**
	 * O tempo dos dias de uma partida. O sorteio é uma cadeia: um dia de chuva puxa outro (a persistência), e ao longo
	 * dos anos as frequências batem com o clima. A mesma semente dá sempre o mesmo tempo, dia a dia.
	 */
	class VEHICLESIM_API FWeatherGenerator
	{
	public:
		FWeatherGenerator(FSiteClimate InClimate, uint32_t InSeed);

		/** O tempo de um dia (os dias são sorteados em ordem e guardados). */
		const FDailyWeather& Day(int DayIndex);

		const FSiteClimate& GetClimate() const { return Climate; }
		uint32_t GetSeed() const { return Seed; }

	private:
		FSiteClimate Climate;
		uint32_t Seed = 1;
		std::vector<FDailyWeather> Days;
	};

	/** Um número de 0 a 1 sorteado só pela semente, pelo dia e por um canal: sem estado, o mesmo sempre. */
	VEHICLESIM_API double Random01(uint32_t Seed, int Day, uint32_t Channel);

	/** A previsão de um dia, feita LeadDays antes: probabilidades e faixas, e não o tempo certo. */
	struct FForecast
	{
		FGameDate Date;
		int LeadDays = 0;
		double RainChance = 0.0;      // chance de chuva (0 a 1)
		double ThunderChance = 0.0;   // chance de trovoada
		double FogChance = 0.0;       // chance de nevoeiro
		double WindMs = 0.0;          // vento previsto (m/s) e a margem para cada lado
		double WindSpreadMs = 0.0;
		double GustMs = 0.0;
		double UpperWindMs = 0.0;
		double UpperSpreadMs = 0.0;
		double Cloud = 0.0;
	};

	/**
	 * A previsão: no dia, quase certa; a cada dia mais longe, ela pende para a média do mês, e a margem cresce. O erro de
	 * cada previsão é sorteado, mas fixo (a mesma previsão do mesmo dia não muda ao ser olhada de novo).
	 */
	VEHICLESIM_API FForecast MakeForecast(FWeatherGenerator& Generator, int Today, int TargetDay);

	/** Os limites de tempo de um lançamento (as regras de lançamento do veículo). */
	struct FLaunchWeatherLimits
	{
		double MaxSurfaceWindMs = 15.0;  // vento médio na plataforma
		double MaxGustMs = 20.0;
		double MaxUpperWindMs = 45.0;    // vento em altitude (o cisalhamento estraga a estrutura no Max-Q)
		double MinCeilingM = 1500.0;     // teto (acompanhar o voo; raios provocados na nuvem)
		bool bNoThunder = true;          // nenhuma trovoada perto
		double MaxRainMm = 10.0;
	};

	/** O que impede um lançamento: nada (pode lançar) ou cada regra violada, já em texto para o jogador. */
	struct FLaunchWeatherVerdict
	{
		bool bGo = true;
		std::vector<std::string> Reasons;
	};

	VEHICLESIM_API FLaunchWeatherVerdict EvaluateLaunchWeather(const FDailyWeather& Weather, const FLaunchWeatherLimits& Limits);

	/** A chance de o tempo permitir o lançamento num dia previsto (pelas probabilidades e margens da previsão). */
	VEHICLESIM_API double LaunchChance(const FForecast& Forecast, const FLaunchWeatherLimits& Limits);

	/**
	 * O vento por altitude que o voo sente, em m/s para o leste e para o norte: o da superfície até 1 km, subindo até o
	 * de altitude a 12 km, e sumindo acima de 25 km, onde o ar já não pesa. Sem tempo (o perfil zero), não há vento.
	 */
	struct VEHICLESIM_API FWindProfile
	{
		double SurfaceMs = 0.0;
		double SurfaceFromDeg = 90.0;
		double UpperMs = 0.0;
		double UpperFromDeg = 90.0;

		static FWindProfile FromWeather(const FDailyWeather& Weather);
		bool IsCalm() const { return SurfaceMs <= 0.0 && UpperMs <= 0.0; }
		/** O vento a uma altitude (m): East e North em m/s, para onde o ar vai. */
		void At(double Altitude, double& East, double& North) const;
	};

	/**
	 * A chuva como se vê no chão: quanto chove na tela (0 a 1), a que velocidade as gotas caem e o vento que as
	 * inclina. Uma chuva comum fica entre 0,04 (garoa) e 0,6; um temporal, de 0,7 a 1: cai muito mais água nele. As
	 * gotas miúdas da garoa caem devagar (uns 5 m/s), e as grossas do temporal, a uns 9 m/s; o vento de um temporal é a
	 * média do vento e das rajadas.
	 */
	struct FRainLook
	{
		double Intensity = 0.0;
		double FallMs = 0.0;
		double WindEastMs = 0.0;   // para onde o ar vai, a 10 m do chão
		double WindNorthMs = 0.0;
	};
	VEHICLESIM_API FRainLook RainAtGround(const FDailyWeather& Weather);

	/** O nome do céu para o jogador ("Céu limpo", "Chuva"...). */
	VEHICLESIM_API const char* SkyName(ESky Sky);

	/** Uma linha de texto para o jogador: "15/03 · Chuva · 3 m/s de leste". */
	VEHICLESIM_API std::string DescribeDay(const FDailyWeather& Weather);

	/** O verdor das estações: quanto o mato está mais verde (+) ou mais seco (−) que a média, pela chuva dos últimos meses. */
	VEHICLESIM_API double SeasonalLush(const FSiteClimate& Climate, const FGameDate& Date);
}
