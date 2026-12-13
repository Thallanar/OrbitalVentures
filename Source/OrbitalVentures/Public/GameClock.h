#pragma once

#include "CoreMinimal.h"
#include "Weather/Weather.h"

/**
 * O relógio da partida: a data do jogo, que anda na vista da base (um dia a cada SecondsPerDay segundos reais na
 * velocidade 1×), e o tempo de cada dia, sorteado do clima do sítio (Weather::FWeatherGenerator). O relógio para
 * durante a contagem final e o voo: o voo tem o próprio tempo. As contas do tempo ficam em Weather, testadas fora do
 * motor; aqui só se guarda a data e se avisa quando ela muda.
 */
class ORBITALVENTURES_API FGameClock
{
public:
	/** Segundos reais por dia de jogo, na velocidade 1× (decisão do usuário, 2026-12-11). */
	static constexpr double SecondsPerDay = 30.0;
	/** As velocidades: pausa, 1×, 2× e 4×. */
	static constexpr int32 SpeedCount = 4;
	static constexpr double SpeedFactors[SpeedCount] = {0.0, 1.0, 2.0, 4.0};

	/** Lê o clima do sítio e começa no dia StartDay (dias desde 1º de janeiro de 2026). Falso se o clima faltar. */
	bool Init(const FString& ClimatePath, uint32 Seed, int32 StartDay);
	bool IsReady() const { return Generator.IsValid(); }

	/** Avança o relógio por RealSeconds segundos reais, na velocidade atual. */
	void Advance(double RealSeconds);
	/** Pula para o começo do dia seguinte (um lançamento adiado). */
	void SkipToNextDay();
	/** Vai direto para um dia (ov.Date). */
	void SetDay(int32 Day);

	void SetSpeed(int32 Index) { Speed = FMath::Clamp(Index, 0, SpeedCount - 1); }
	int32 GetSpeed() const { return Speed; }

	int32 GetDay() const { return FMath::FloorToInt32(DayTime); }
	Weather::FGameDate GetDate() const { return Weather::FGameDate{GetDay()}; }
	const Weather::FDailyWeather& Today();
	Weather::FForecast Forecast(int32 LeadDays);
	const Weather::FSiteClimate& GetClimate() const { return Generator->GetClimate(); }

	/**
	 * Força o tempo (ov.Weather, para testar): um céu com valores típicos dele, mantendo a data e o vento do dia
	 * sorteado. Vale de um dia para o outro, até ClearForcedWeather ou um lançamento adiado (SkipToNextDay): com ele
	 * valendo só até o fim do dia, o tempo sorteado voltava em 30 s, no meio da análise de quem testava.
	 */
	void ForceWeather(Weather::ESky Sky);
	void ClearForcedWeather() { bForced = false; }
	bool IsWeatherForced() const { return bForced; }

	/** Verdadeiro uma vez a cada troca de dia (ou de mês), para quem precisa reagir: o tempo visível, a vegetação. */
	bool ConsumeDayChanged();
	bool ConsumeMonthChanged();

private:
	TUniquePtr<Weather::FWeatherGenerator> Generator;
	double DayTime = 0.0;
	int32 Speed = 1;
	int32 SeenDay = -1;
	int32 SeenMonth = -1;
	bool bForced = false;
	int32 ForcedDay = -1;
	Weather::FDailyWeather Forced;
};
