#include "Vehicle/PreflightReadout.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "Orbital/MathUtil.h"

namespace Vehicle
{
	namespace
	{
		constexpr double PreflightKilogramsPerTonne = 1000.0;
		constexpr double PreflightMetersPerKilometer = 1000.0;
		constexpr double PreflightPascalsPerKilopascal = 1000.0;

		/** O tombo, para o jogador, é o ângulo até onde o foguete inclina: a agressividade 0..1 vira 5° a 40°. */
		double AggressivenessToDegrees(double Aggressiveness)
		{
			return Orbital::RadToDeg(PitchoverKickAngle(Aggressiveness));
		}

		double DegreesToAggressiveness(double Degrees)
		{
			const double Min = AggressivenessToDegrees(0.0);
			const double Max = AggressivenessToDegrees(1.0);
			return std::clamp((Degrees - Min) / (Max - Min), 0.0, 1.0);
		}

		double ProfileValue(const FAscentProfile& Profile, EPreflightField Field)
		{
			switch (Field)
			{
			case EPreflightField::TargetAltitude: return Profile.TargetAltitude / PreflightMetersPerKilometer;
			case EPreflightField::TargetInclination: return Orbital::RadToDeg(Profile.TargetInclination);
			case EPreflightField::PitchoverAltitude: return Profile.PitchoverAltitude;
			case EPreflightField::PitchoverRate: return Orbital::RadToDeg(Profile.PitchoverRate);
			case EPreflightField::Aggressiveness: return AggressivenessToDegrees(Profile.Aggressiveness);
			case EPreflightField::Payload: break;
			}
			return 0.0;
		}

		/** O resultado do voo, como a previsão diz: curto, para caber numa linha. */
		const char* OutcomeText(EFlightOutcome Outcome)
		{
			switch (Outcome)
			{
			case EFlightOutcome::InFlight: return "SEM RESULTADO";
			case EFlightOutcome::OrbitAchieved: return "ÓRBITA";
			case EFlightOutcome::SuborbitalCutoff: return "SUBORBITAL";
			case EFlightOutcome::PropellantExhausted: return "SEM PROPELENTE";
			case EFlightOutcome::StructuralFailure: return "FALHA ESTRUTURAL";
			case EFlightOutcome::Impact: return "IMPACTO";
			}
			return "";
		}

		/** Por que o voo não chega à órbita, numa frase. */
		const char* FailureReason(EFlightOutcome Outcome)
		{
			switch (Outcome)
			{
			case EFlightOutcome::SuborbitalCutoff: return "o motor corta com o perigeu dentro da atmosfera";
			case EFlightOutcome::PropellantExhausted: return "o propelente acaba antes da órbita";
			case EFlightOutcome::StructuralFailure: return "a estrutura não aguenta a pressão do ar";
			case EFlightOutcome::Impact: return "o foguete cai";
			default: return "o voo não termina";
			}
		}

		FReadoutLine Pending(const char* Label, const char* Unit)
		{
			return {Label, "…", Unit, EReadoutStatus::Inactive};
		}

		FReadoutLine EngineOutLine(const FAscentPrediction& Prediction)
		{
			FReadoutLine Line{"Perda de 1 motor", "—", "", EReadoutStatus::Inactive};
			if (Prediction.bEngineOutChecked)
			{
				const bool bSurvives = Prediction.EngineOutOutcome == EFlightOutcome::OrbitAchieved;
				Line.Value = bSurvives ? "SUPORTA" : "PERDE A ÓRBITA";
				Line.Status = bSurvives ? EReadoutStatus::Nominal : EReadoutStatus::Caution;
			}
			return Line;
		}

		FReadoutPanel MakePredictionPanel(const FVehicleDef& Definition, const FAscentPrediction* Prediction)
		{
			FReadoutPanel Panel{"PREVISÃO DO VOO", {}};
			if (!Prediction)
			{
				Panel.Lines = {Pending("Resultado", ""), Pending("Órbita", "km"), Pending("Inclinação", "°"),
					Pending("Duração da subida", ""), Pending("Δv que sobra", "m/s"), Pending("Max-Q", "kPa"),
					Pending("Giro do 2º estágio", "°"), Pending("Perda de 1 motor", "")};
				return Panel;
			}

			const FAscentPrediction& P = *Prediction;
			const bool bOrbit = P.Outcome == EFlightOutcome::OrbitAchieved;

			FReadoutLine Result{"Resultado", OutcomeText(P.Outcome), "", bOrbit ? EReadoutStatus::Nominal : EReadoutStatus::Warning};
			FReadoutLine Orbit{"Órbita", "—", "km", EReadoutStatus::Inactive};
			if (bOrbit)
			{
				Orbit.Value = FormatDecimal(P.PeriapsisAltitude / PreflightMetersPerKilometer, 0) + " × "
					+ FormatDecimal(P.ApoapsisAltitude / PreflightMetersPerKilometer, 0);
				Orbit.Status = EReadoutStatus::Nominal;
			}
			const FReadoutLine Inclination{"Inclinação", FormatDecimal(Orbital::RadToDeg(P.Inclination), 1), "°",
				P.bInclinationReachable ? EReadoutStatus::Nominal : EReadoutStatus::Caution};
			// Até a inserção, ou até a falha: o relógio da missão no instante em que a previsão termina.
			const FReadoutLine Duration{bOrbit ? "Inserção" : "Fim do voo", FormatMissionClock(P.EndTime), "",
				bOrbit ? EReadoutStatus::Nominal : EReadoutStatus::Warning};

			FReadoutLine DeltaV{"Δv que sobra", FormatDecimal(P.DeltaVMargin, 0), "m/s"};
			DeltaV.Status = !bOrbit ? EReadoutStatus::Warning
				: P.DeltaVMargin < PreflightDeltaVCaution ? EReadoutStatus::Caution
				: EReadoutStatus::Nominal;

			FReadoutLine MaxQ{"Max-Q", FormatDecimal(P.PeakDynamicPressure / PreflightPascalsPerKilopascal, 1), "kPa"};
			MaxQ.Status = P.Outcome == EFlightOutcome::StructuralFailure
				? EReadoutStatus::Warning
				: ClassifyDynamicPressure(P.PeakDynamicPressure, Definition.MaxDynamicPressure);
			if (Definition.MaxDynamicPressure > 0.0)
			{
				MaxQ.Fraction = std::clamp(P.PeakDynamicPressure / Definition.MaxDynamicPressure, 0.0, 1.0);
			}

			const double TurnDegrees = Orbital::RadToDeg(P.UpperStageTurn);
			FReadoutLine Turn{"Giro do 2º estágio", FormatDecimal(TurnDegrees, 1), "°"};
			Turn.Status = !bOrbit ? EReadoutStatus::Inactive
				: TurnDegrees > PreflightUpperStageTurnCaution ? EReadoutStatus::Caution
				: EReadoutStatus::Nominal;

			Panel.Lines = {Result, Orbit, Inclination, Duration, DeltaV, MaxQ, Turn, EngineOutLine(P)};
			return Panel;
		}

		FReadoutPanel MakeSuggestionPanel(const FAscentSuggestion* Suggestion)
		{
			FReadoutPanel Panel{"COM O PERFIL SUGERIDO", {}};
			if (!Suggestion)
			{
				Panel.Lines = {Pending("Resultado", ""), Pending("Δv que sobra", "m/s"), Pending("Perda de 1 motor", "")};
				return Panel;
			}
			if (!Suggestion->bReachesOrbit)
			{
				// Nem o melhor perfil da busca chega lá: é a carga ou a órbita que precisa mudar.
				Panel.Lines = {{"Resultado", "SEM ÓRBITA", "", EReadoutStatus::Warning},
					{"Nenhum perfil chega lá", "", "", EReadoutStatus::Warning}};
				return Panel;
			}
			const FAscentPrediction& P = Suggestion->Prediction;
			Panel.Lines = {
				{"Resultado", OutcomeText(P.Outcome), "", EReadoutStatus::Nominal},
				{"Δv que sobra", FormatDecimal(P.DeltaVMargin, 0), "m/s",
					P.DeltaVMargin < PreflightDeltaVCaution ? EReadoutStatus::Caution : EReadoutStatus::Nominal},
				EngineOutLine(P),
			};
			return Panel;
		}
	}

	FPreflightFieldInfo GetPreflightField(EPreflightField Field, const FLaunchSite& Site)
	{
		switch (Field)
		{
		case EPreflightField::Payload:
			return {"Carga", "t", {1.0, 25.0, 0.5, 1}, false};
		case EPreflightField::TargetAltitude:
			return {"Altitude da órbita", "km", {150.0, 1000.0, 10.0, 0}, false};
		case EPreflightField::TargetInclination:
			return {"Inclinação", "°", {Orbital::RadToDeg(std::abs(Site.Latitude)), 110.0, 0.1, 1}, false};
		case EPreflightField::PitchoverAltitude:
			return {"Início do giro", "m", {100.0, 2000.0, 50.0, 0}, true};
		case EPreflightField::PitchoverRate:
			return {"Taxa do tombo", "°/s", {0.1, 2.0, 0.05, 2}, true};
		case EPreflightField::Aggressiveness:
			return {"Ângulo do tombo", "°", {AggressivenessToDegrees(0.0), AggressivenessToDegrees(1.0), 0.5, 1}, true};
		}
		return {};
	}

	double GetPreflightValue(const FPreflightSettings& Settings, EPreflightField Field)
	{
		if (Field == EPreflightField::Payload)
		{
			return Settings.PayloadMass / PreflightKilogramsPerTonne;
		}
		return ProfileValue(Settings.Profile, Field);
	}

	void SetPreflightValue(FPreflightSettings& Settings, EPreflightField Field, double DisplayValue, const FLaunchSite& Site)
	{
		const FPreflightFieldInfo Info = GetPreflightField(Field, Site);
		// O passo conta a partir do zero, e o limite vem depois: a inclinação mínima, que é a latitude, fica alcançável.
		const double Snapped = std::round(DisplayValue / Info.Range.Step) * Info.Range.Step;
		const double Value = std::clamp(Snapped, Info.Range.Min, Info.Range.Max);
		FAscentProfile& Profile = Settings.Profile;
		switch (Field)
		{
		case EPreflightField::Payload: Settings.PayloadMass = Value * PreflightKilogramsPerTonne; break;
		case EPreflightField::TargetAltitude: Profile.TargetAltitude = Value * PreflightMetersPerKilometer; break;
		case EPreflightField::TargetInclination: Profile.TargetInclination = Orbital::DegToRad(Value); break;
		case EPreflightField::PitchoverAltitude: Profile.PitchoverAltitude = Value; break;
		case EPreflightField::PitchoverRate: Profile.PitchoverRate = Orbital::DegToRad(Value); break;
		case EPreflightField::Aggressiveness: Profile.Aggressiveness = DegreesToAggressiveness(Value); break;
		}
		if (Info.bProfile)
		{
			Settings.bFollowSuggestion = false;
		}
	}

	FPreflightSettings MakeDefaultPreflightSettings(const FLaunchSite& Site, double PayloadMass)
	{
		FPreflightSettings Settings;
		Settings.PayloadMass = PayloadMass;
		Settings.Profile.TargetInclination = std::abs(Site.Latitude);
		return Settings;
	}

	FPreflightReadout BuildPreflightReadout(const FVehicleDef& Definition, const FLaunchSite& Site, const FPreflightSettings& Settings,
		const FAscentPrediction* Prediction, const FAscentSuggestion* Suggestion)
	{
		FPreflightReadout Readout;
		Readout.Title = Definition.Name + " · " + FormatDecimal(Settings.PayloadMass / PreflightKilogramsPerTonne, 1) + " t · " + Site.Name;
		Readout.Panels = {MakePredictionPanel(Definition, Prediction), MakeSuggestionPanel(Suggestion)};

		for (int Index = 0; Index < PreflightFieldCount; ++Index)
		{
			const EPreflightField Field = static_cast<EPreflightField>(Index);
			const FPreflightFieldInfo Info = GetPreflightField(Field, Site);
			Readout.FieldValues.push_back(FormatDecimal(GetPreflightValue(Settings, Field), Info.Range.Decimals));
			const bool bHasSuggestion = Info.bProfile && Suggestion && Suggestion->bReachesOrbit;
			Readout.FieldSuggested.push_back(bHasSuggestion
				? FormatDecimal(ProfileValue(Suggestion->Profile, Field), Info.Range.Decimals)
				: std::string());
		}

		if (!Prediction)
		{
			Readout.Verdict = "Simulando o voo…";
			Readout.VerdictStatus = EReadoutStatus::Inactive;
		}
		else if (Prediction->Outcome != EFlightOutcome::OrbitAchieved)
		{
			Readout.Verdict = std::string("Não chega à órbita: ") + FailureReason(Prediction->Outcome) + ".";
			Readout.VerdictStatus = EReadoutStatus::Warning;
		}
		else
		{
			// Na órbita, o resumo é a pior leitura da previsão.
			Readout.VerdictStatus = EReadoutStatus::Nominal;
			for (const FReadoutLine& Line : Readout.Panels[0].Lines)
			{
				Readout.VerdictStatus = std::max(Readout.VerdictStatus, Line.Status);
			}
			Readout.Verdict = "Chega à órbita com " + FormatDecimal(Prediction->DeltaVMargin, 0) + " m/s de folga";
			Readout.Verdict += Readout.VerdictStatus == EReadoutStatus::Nominal ? "." : ", com pontos de atenção.";
		}

		Readout.Notice = Settings.bFollowSuggestion
			? "O perfil segue a sugestão. Mexer nele passa o controle para você. Espaço inicia a contagem final."
			: "Perfil ajustado à mão. Espaço inicia a contagem final.";
		return Readout;
	}

	FReadoutPanel BuildWeatherPanel(const std::vector<Weather::FForecast>& Days, const Weather::FLaunchWeatherLimits& Limits)
	{
		FReadoutPanel Panel;
		Panel.Title = "TEMPO · CHANCE DE LANÇAR";
		for (size_t Index = 0; Index < Days.size(); ++Index)
		{
			const Weather::FForecast& F = Days[Index];
			const double Chance = Weather::LaunchChance(F, Limits);
			char Value[64];
			std::snprintf(Value, sizeof(Value), "%.0f%%", 100.0 * Chance);
			char Label[96];
			const std::string Day = F.Date.ToString().substr(0, 5);
			if (Index == 0)
			{
				std::snprintf(Label, sizeof(Label), "Hoje %s · chuva %.0f%% · %.0f m/s", Day.c_str(), 100.0 * F.RainChance, F.WindMs);
			}
			else
			{
				std::snprintf(Label, sizeof(Label), "%s · chuva %.0f%% · %.0f m/s", Day.c_str(), 100.0 * F.RainChance, F.WindMs);
			}
			FReadoutLine Line;
			Line.Label = Label;
			// O nevoeiro só aparece onde ele é provável: num sítio sem nevoeiro, a linha fica como antes.
			if (F.FogChance >= 0.1)
			{
				char Fog[32];
				std::snprintf(Fog, sizeof(Fog), " · nevoeiro %.0f%%", 100.0 * F.FogChance);
				Line.Label += Fog;
			}
			Line.Value = Value;
			Line.Unit = "";
			Line.Status = Chance >= 0.7 ? EReadoutStatus::Nominal : Chance >= 0.4 ? EReadoutStatus::Caution : EReadoutStatus::Warning;
			Line.Fraction = Chance;
			Panel.Lines.push_back(Line);
		}
		return Panel;
	}
}
