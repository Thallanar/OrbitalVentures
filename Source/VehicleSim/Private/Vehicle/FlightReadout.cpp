#include "Vehicle/FlightReadout.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "Orbital/Constants.h"
#include "Orbital/MathUtil.h"

namespace Vehicle
{
	namespace
	{
		constexpr double ReadoutMetersPerKilometer = 1000.0;
		constexpr double ReadoutKilogramsPerTonne = 1000.0;
		constexpr double ReadoutPascalsPerKilopascal = 1000.0;

		bool IsPoweredPhase(EFlightPhase Phase)
		{
			return Phase != EFlightPhase::StagingCoast && Phase != EFlightPhase::Orbit && Phase != EFlightPhase::Finished;
		}

		/** Estágios contados a partir de 1, como a sala de controle fala. */
		std::string StageNumber(int StageIndex)
		{
			return std::to_string(StageIndex + 1);
		}

		double Clamp01(double Value)
		{
			return std::clamp(Value, 0.0, 1.0);
		}

		const char* PhaseText(EFlightPhase Phase)
		{
			switch (Phase)
			{
			case EFlightPhase::VerticalAscent: return "SUBIDA VERTICAL";
			case EFlightPhase::Pitchover: return "MANOBRA DE ARFAGEM";
			case EFlightPhase::GravityTurn: return "GIRO GRAVITACIONAL";
			case EFlightPhase::StagingCoast: return "SEPARAÇÃO DE ESTÁGIO";
			case EFlightPhase::ClosedLoop: return "GUIAGEM EM MALHA FECHADA";
			case EFlightPhase::Orbit: return "EM ÓRBITA";
			case EFlightPhase::Finished: return "VOO ENCERRADO";
			}
			return "";
		}

		const char* OutcomeText(EFlightOutcome Outcome)
		{
			switch (Outcome)
			{
			case EFlightOutcome::InFlight: return "";
			case EFlightOutcome::OrbitAchieved: return "ÓRBITA ATINGIDA";
			case EFlightOutcome::SuborbitalCutoff: return "SUBORBITAL";
			case EFlightOutcome::PropellantExhausted: return "SEM PROPELENTE";
			case EFlightOutcome::StructuralFailure: return "FALHA ESTRUTURAL";
			case EFlightOutcome::Impact: return "IMPACTO";
			}
			return "";
		}

		const char* StatusText(EReadoutStatus Status)
		{
			switch (Status)
			{
			case EReadoutStatus::Inactive: return "AGUARDANDO";
			case EReadoutStatus::Nominal: return "NOMINAL";
			case EReadoutStatus::Caution: return "ATENÇÃO";
			case EReadoutStatus::Warning: return "FALHA";
			}
			return "";
		}

		FReadoutEvent MakeEventLine(const FFlightEvent& Event)
		{
			FReadoutEvent Line;
			Line.Clock = FormatMissionClock(Event.Time);
			const std::string Stage = StageNumber(Event.StageIndex);
			switch (Event.Type)
			{
			case EFlightEventType::Liftoff:
				Line.Text = "Decolagem";
				break;
			case EFlightEventType::PitchoverStart:
				Line.Text = "Início do giro";
				break;
			case EFlightEventType::MaxQ:
				Line.Text = "Max-Q: " + FormatDecimal(Event.Value / ReadoutPascalsPerKilopascal, 1) + " kPa";
				break;
			case EFlightEventType::FairingJettison:
				Line.Text = "Carenagem ejetada";
				break;
			case EFlightEventType::StageCutoff:
				Line.Text = "Corte do estágio " + Stage;
				break;
			case EFlightEventType::StageSeparation:
				Line.Text = "Separação do estágio " + Stage;
				break;
			case EFlightEventType::StageIgnition:
				Line.Text = "Ignição do estágio " + Stage;
				break;
			case EFlightEventType::EngineFailure:
				Line.Text = "Falha de motor no estágio " + Stage + ": " + FormatDecimal(Event.Value, 0) + " perdido(s)";
				Line.Status = EReadoutStatus::Warning;
				break;
			case EFlightEventType::StructuralFailure:
				Line.Text = "Falha estrutural: Q " + FormatDecimal(Event.Value / ReadoutPascalsPerKilopascal, 1) + " kPa";
				Line.Status = EReadoutStatus::Warning;
				break;
			case EFlightEventType::OrbitInsertion:
				Line.Text = "Inserção orbital";
				break;
			case EFlightEventType::PayloadSeparation:
				Line.Text = "Separação da carga";
				break;
			case EFlightEventType::Impact:
				Line.Text = "Impacto";
				Line.Status = EReadoutStatus::Warning;
				break;
			}
			return Line;
		}

		FReadoutPanel MakeFlightPanel(const FLaunchSimulation& Simulation, const FTelemetry& T)
		{
			const FVehicleDef& Definition = Simulation.GetDefinition();
			const double MaxAcceleration = Simulation.GetProfile().MaxAcceleration;

			FReadoutLine Q{"Pressão dinâmica", FormatDecimal(T.DynamicPressure / ReadoutPascalsPerKilopascal, 1), "kPa"};
			Q.Status = Simulation.GetOutcome() == EFlightOutcome::StructuralFailure
				? EReadoutStatus::Warning
				: ClassifyDynamicPressure(T.DynamicPressure, Definition.MaxDynamicPressure);
			if (Definition.MaxDynamicPressure > 0.0)
			{
				Q.Fraction = Clamp01(T.DynamicPressure / Definition.MaxDynamicPressure);
			}

			FReadoutLine Acceleration{"Aceleração", FormatDecimal(T.ThrustAcceleration / Orbital::Constants::StandardGravity, 2), "g"};
			if (MaxAcceleration > 0.0)
			{
				Acceleration.Fraction = Clamp01(T.ThrustAcceleration / MaxAcceleration);
			}

			return {"VOO", {
				{"Altitude", FormatDecimal(T.Altitude / ReadoutMetersPerKilometer, 1), "km"},
				{"Velocidade inercial", FormatDecimal(T.InertialSpeed, 0), "m/s"},
				{"Velocidade do ar", FormatDecimal(T.Airspeed, 0), "m/s"},
				{"Mach", FormatDecimal(T.Mach, 2), ""},
				Q,
				{"Arfagem", FormatDecimal(Orbital::RadToDeg(T.PitchAngle), 1), "°"},
				Acceleration,
			}};
		}

		FReadoutPanel MakePropulsionPanel(const FLaunchSimulation& Simulation, const FTelemetry& T, bool bPowered)
		{
			const FVehicleDef& Definition = Simulation.GetDefinition();
			const int StageEngines = Definition.Stages[T.StageIndex].EngineCount;

			FReadoutLine Engines{"Motores", std::to_string(T.ActiveEngines) + "/" + std::to_string(StageEngines), ""};
			Engines.Status = ClassifyEngines(T.ActiveEngines, StageEngines, bPowered);

			FReadoutLine Throttle{"Acelerador", FormatDecimal(T.Throttle * 100.0, 0), "%"};
			Throttle.Status = bPowered ? EReadoutStatus::Nominal : EReadoutStatus::Inactive;
			Throttle.Fraction = Clamp01(T.Throttle);

			FReadoutLine Fairing{"Carenagem", "SEM", ""};
			if (Definition.FairingMass > 0.0)
			{
				Fairing.Value = T.bFairingAttached ? "PRESA" : "EJETADA";
			}
			Fairing.Status = EReadoutStatus::Inactive;

			return {"PROPULSÃO", {
				{"Estágio", StageNumber(T.StageIndex) + " de " + std::to_string(Definition.Stages.size()), ""},
				Engines,
				Throttle,
				{"Massa", FormatDecimal(T.Mass / ReadoutKilogramsPerTonne, 1), "t"},
				{"Δv restante", FormatDecimal(T.DeltaVRemaining, 0), "m/s"},
				Fairing,
			}};
		}

		FReadoutPanel MakeTrajectoryPanel(const FLaunchSimulation& Simulation, const FTelemetry& T, bool bLaunched)
		{
			const FReadoutLine Target{"Órbita alvo", FormatDecimal(Simulation.GetProfile().TargetAltitude / ReadoutMetersPerKilometer, 0), "km", EReadoutStatus::Inactive};
			const FReadoutLine TargetInclination{"Inclinação alvo", FormatDecimal(Orbital::RadToDeg(Simulation.GetLaunchPlane().Inclination), 2), "°", EReadoutStatus::Inactive};
			if (!bLaunched)
			{
				// Na mesa ainda não há trajetória: o "plano da órbita" do foguete parado, girando com a Terra, teria
				// inclinação igual à latitude e perigeu perto do centro da Terra, números certos que só confundem.
				return {"TRAJETÓRIA", {
					{"Apogeu", "—", "km", EReadoutStatus::Inactive},
					{"Perigeu", "—", "km", EReadoutStatus::Inactive},
					{"Inclinação", "—", "°", EReadoutStatus::Inactive},
					Target,
					TargetInclination,
				}};
			}

			FReadoutLine Apoapsis{"Apogeu", "ESCAPE", ""};
			if (std::isfinite(T.ApoapsisAltitude))
			{
				Apoapsis.Value = FormatDecimal(T.ApoapsisAltitude / ReadoutMetersPerKilometer, 1);
				Apoapsis.Unit = "km";
			}

			return {"TRAJETÓRIA", {
				Apoapsis,
				{"Perigeu", FormatDecimal(T.PeriapsisAltitude / ReadoutMetersPerKilometer, 1), "km"},
				{"Inclinação", FormatDecimal(Orbital::RadToDeg(T.Inclination), 2), "°"},
				Target,
				TargetInclination,
			}};
		}
	}

	EReadoutStatus ClassifyDynamicPressure(double DynamicPressure, double MaxDynamicPressure)
	{
		if (MaxDynamicPressure <= 0.0)
		{
			return EReadoutStatus::Nominal;
		}
		if (DynamicPressure >= MaxDynamicPressure)
		{
			return EReadoutStatus::Warning;
		}
		if (DynamicPressure >= ReadoutDynamicPressureCaution * MaxDynamicPressure)
		{
			return EReadoutStatus::Caution;
		}
		return EReadoutStatus::Nominal;
	}

	EReadoutStatus ClassifyEngines(int ActiveEngines, int StageEngines, bool bPowered)
	{
		if (!bPowered)
		{
			return EReadoutStatus::Inactive;
		}
		if (ActiveEngines <= 0)
		{
			return EReadoutStatus::Warning;
		}
		return ActiveEngines < StageEngines ? EReadoutStatus::Caution : EReadoutStatus::Nominal;
	}

	std::string FormatMissionClock(double Time)
	{
		// Contagem regressiva arredonda para cima: a 9,5 s do zero, o relógio ainda mostra T-00:00:10.
		const bool bCountdown = Time < 0.0;
		const long long Total = bCountdown ? static_cast<long long>(std::ceil(-Time)) : static_cast<long long>(std::floor(Time));
		char Buffer[32];
		std::snprintf(Buffer, sizeof(Buffer), "T%c%02lld:%02lld:%02lld",
			bCountdown ? '-' : '+', Total / 3600, (Total / 60) % 60, Total % 60);
		return Buffer;
	}

	std::string FormatDecimal(double Value, int Decimals)
	{
		// Sem "-0,0": um valor que arredonda para zero perde o sinal.
		if (std::abs(Value) < 0.5 * std::pow(10.0, -Decimals))
		{
			Value = 0.0;
		}
		char Buffer[64];
		std::snprintf(Buffer, sizeof(Buffer), "%.*f", Decimals, Value);
		std::string Text = Buffer;
		std::replace(Text.begin(), Text.end(), '.', ',');
		return Text;
	}

	FFlightReadout BuildFlightReadout(const FLaunchSimulation& Simulation, bool bLaunched, double TimeWarp, double SecondsToLaunch)
	{
		const FTelemetry T = Simulation.GetTelemetry();
		const EFlightOutcome Outcome = Simulation.GetOutcome();
		const bool bPowered = bLaunched && Outcome == EFlightOutcome::InFlight && IsPoweredPhase(T.Phase);

		FFlightReadout Readout;
		Readout.VehicleName = Simulation.GetDefinition().Name;
		Readout.SiteName = Simulation.GetSite().Name;
		Readout.WarpText = FormatDecimal(TimeWarp, std::floor(TimeWarp) == TimeWarp ? 0 : 1) + "×";
		Readout.Panels = {
			MakeFlightPanel(Simulation, T),
			MakePropulsionPanel(Simulation, T, bPowered),
			MakeTrajectoryPanel(Simulation, T, bLaunched),
		};

		if (!bLaunched && std::isfinite(SecondsToLaunch) && SecondsToLaunch >= 0.0)
		{
			// No zero exato, o foguete ainda não saiu: o relógio fica em T-, e não em T+.
			Readout.Clock = SecondsToLaunch > 0.0 ? FormatMissionClock(-SecondsToLaunch) : "T-00:00:00";
			Readout.PhaseText = "CONTAGEM FINAL";
			Readout.Status = EReadoutStatus::Inactive;
			Readout.StatusText = StatusText(Readout.Status);
			return Readout;
		}
		if (!bLaunched)
		{
			Readout.Clock = "T-00:00:00";
			Readout.PhaseText = "NA PLATAFORMA";
			Readout.Status = EReadoutStatus::Inactive;
			Readout.StatusText = StatusText(Readout.Status);
			Readout.Notice = "Na plataforma. Espaço inicia a contagem final; as setas ↑ e ↓ aceleram o tempo, C troca a câmera e M abre o mapa.";
			return Readout;
		}

		Readout.Clock = FormatMissionClock(T.Time);
		Readout.PhaseText = PhaseText(T.Phase);
		for (const FFlightEvent& Event : Simulation.GetEvents())
		{
			Readout.Events.push_back(MakeEventLine(Event));
		}

		if (Outcome != EFlightOutcome::InFlight)
		{
			Readout.Status = Outcome == EFlightOutcome::OrbitAchieved ? EReadoutStatus::Nominal : EReadoutStatus::Warning;
			Readout.StatusText = OutcomeText(Outcome);
			return Readout;
		}

		// Em voo, o estado geral é a pior leitura dos consoles.
		Readout.Status = EReadoutStatus::Nominal;
		for (const FReadoutPanel& Panel : Readout.Panels)
		{
			for (const FReadoutLine& Line : Panel.Lines)
			{
				Readout.Status = std::max(Readout.Status, Line.Status);
			}
		}
		Readout.StatusText = StatusText(Readout.Status);
		return Readout;
	}
}
