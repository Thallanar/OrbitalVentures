#include "GameClock.h"

bool FGameClock::Init(const FString& ClimatePath, uint32 Seed, int32 StartDay)
{
	Weather::FSiteClimate Climate;
	std::string Error;
	if (!Weather::LoadClimate(TCHAR_TO_UTF8(*ClimatePath), Climate, &Error))
	{
		UE_LOG(LogTemp, Warning, TEXT("Clima: %s"), UTF8_TO_TCHAR(Error.c_str()));
		return false;
	}
	Generator = MakeUnique<Weather::FWeatherGenerator>(Climate, Seed);
	DayTime = FMath::Max(StartDay, 0);
	SeenDay = -1;
	SeenMonth = -1;
	return true;
}

void FGameClock::Advance(double RealSeconds)
{
	DayTime += RealSeconds * SpeedFactors[Speed] / SecondsPerDay;
}

void FGameClock::SkipToNextDay()
{
	// Um lançamento adiado espera o tempo de verdade: com o tempo forçado, um temporal o adiaria para sempre.
	bForced = false;
	DayTime = FMath::FloorToDouble(DayTime) + 1.0;
}

void FGameClock::SetDay(int32 Day)
{
	DayTime = FMath::Max(Day, 0);
}

const Weather::FDailyWeather& FGameClock::Today()
{
	if (bForced && ForcedDay != GetDay())
	{
		// O tempo forçado continua no dia seguinte, com a data e o vento dele.
		ForceWeather(Forced.Sky);
	}
	return bForced ? Forced : Generator->Day(GetDay());
}

void FGameClock::ForceWeather(Weather::ESky Sky)
{
	// Parte do dia sorteado (a data e o vento) e troca o céu por valores típicos dele.
	Forced = Generator->Day(GetDay());
	Forced.Sky = Sky;
	switch (Sky)
	{
	case Weather::ESky::Clear:        Forced.Cloud = 0.1;  Forced.RainMm = 0.0;  Forced.bThunder = false; Forced.CeilingM = 10000.0; break;
	case Weather::ESky::PartlyCloudy: Forced.Cloud = 0.5;  Forced.RainMm = 0.0;  Forced.bThunder = false; Forced.CeilingM = 2500.0;  break;
	case Weather::ESky::Overcast:     Forced.Cloud = 0.85; Forced.RainMm = 0.0;  Forced.bThunder = false; Forced.CeilingM = 1600.0;  break;
	case Weather::ESky::Rain:         Forced.Cloud = 0.95; Forced.RainMm = 15.0; Forced.bThunder = false; Forced.CeilingM = 800.0;   break;
	case Weather::ESky::Storm:        Forced.Cloud = 1.0;  Forced.RainMm = 40.0; Forced.bThunder = true;  Forced.CeilingM = 500.0;
		Forced.GustMs = FMath::Max(Forced.GustMs, Forced.WindMs + 12.0); break;
	case Weather::ESky::Fog:          Forced.Cloud = 0.95; Forced.RainMm = 0.0;  Forced.bThunder = false; Forced.CeilingM = 80.0;
		Forced.WindMs *= 0.4; Forced.GustMs *= 0.4; break;
	}
	bForced = true;
	ForcedDay = GetDay();
}

Weather::FForecast FGameClock::Forecast(int32 LeadDays)
{
	return Weather::MakeForecast(*Generator, GetDay(), GetDay() + LeadDays);
}

bool FGameClock::ConsumeDayChanged()
{
	if (GetDay() == SeenDay)
	{
		return false;
	}
	SeenDay = GetDay();
	return true;
}

bool FGameClock::ConsumeMonthChanged()
{
	const int32 Month = GetDate().Month() + 12 * GetDate().Year();
	if (Month == SeenMonth)
	{
		return false;
	}
	SeenMonth = Month;
	return true;
}
