#include <cmath>
#include <string>

#include "TestHarness.h"

#include "Vehicle/FlightReadout.h"
#include "Vehicle/ReferenceVehicles.h"

using namespace Vehicle;

namespace
{
	constexpr double ReadoutTestPayloadMass = 10000.0; // kg, o mesmo voo que a Unreal monta

	FLaunchSimulation MakeAlcantaraFlight(const FVehicleDef& Definition)
	{
		const FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
		FAscentProfile Profile;
		Profile.TargetInclination = std::abs(Site.Latitude);
		return FLaunchSimulation(Definition, Site, Profile);
	}

	FLaunchSimulation MakeAlcantaraFlight()
	{
		return MakeAlcantaraFlight(ReferenceVehicles::MakeKestrel9(ReadoutTestPayloadMass));
	}

	void StepUntil(FLaunchSimulation& Sim, double Time)
	{
		while (Sim.GetTime() < Time && Sim.GetOutcome() == EFlightOutcome::InFlight)
		{
			Sim.Step();
		}
	}

	const FReadoutLine* FindLine(const FFlightReadout& Readout, const std::string& Label)
	{
		for (const FReadoutPanel& Panel : Readout.Panels)
		{
			for (const FReadoutLine& Line : Panel.Lines)
			{
				if (Line.Label == Label)
				{
					return &Line;
				}
			}
		}
		return nullptr;
	}
}

OV_TEST(MissionClockTruncatesAndCountsDown)
{
	OV_CHECK(FormatMissionClock(0.0) == "T+00:00:00");
	OV_CHECK(FormatMissionClock(151.9) == "T+00:02:31");
	OV_CHECK(FormatMissionClock(3725.0) == "T+01:02:05");
	// Na contagem regressiva, o relógio só chega a zero no zero.
	OV_CHECK(FormatMissionClock(-9.5) == "T-00:00:10");
}

OV_TEST(DecimalsUseCommaWithoutNegativeZero)
{
	OV_CHECK(FormatDecimal(12.345, 1) == "12,3");
	OV_CHECK(FormatDecimal(7812.4, 0) == "7812");
	OV_CHECK(FormatDecimal(-3.26, 1) == "-3,3");
	OV_CHECK(FormatDecimal(-0.04, 1) == "0,0");
}

OV_TEST(DynamicPressureTurnsAmberNearStructuralLimit)
{
	OV_CHECK(ClassifyDynamicPressure(47.9e3, 60e3) == EReadoutStatus::Nominal);
	OV_CHECK(ClassifyDynamicPressure(48e3, 60e3) == EReadoutStatus::Caution);
	OV_CHECK(ClassifyDynamicPressure(60e3, 60e3) == EReadoutStatus::Warning);
	OV_CHECK(ClassifyDynamicPressure(1e6, 0.0) == EReadoutStatus::Nominal); // sem limite definido
}

OV_TEST(EngineCountTurnsAmberOnEngineOut)
{
	OV_CHECK(ClassifyEngines(9, 9, false) == EReadoutStatus::Inactive);
	OV_CHECK(ClassifyEngines(9, 9, true) == EReadoutStatus::Nominal);
	OV_CHECK(ClassifyEngines(8, 9, true) == EReadoutStatus::Caution);
	OV_CHECK(ClassifyEngines(0, 9, true) == EReadoutStatus::Warning);
}

OV_TEST(ReadoutCountsDownBeforeLaunch)
{
	const FLaunchSimulation Sim = MakeAlcantaraFlight();
	// O relógio arredonda a contagem para cima: a 9,5 s do zero ainda mostra T-00:00:10.
	const FFlightReadout Readout = BuildFlightReadout(Sim, false, 1.0, 9.5);

	OV_CHECK(Readout.Clock == "T-00:00:10");
	OV_CHECK(Readout.PhaseText == "CONTAGEM FINAL");
	OV_CHECK(Readout.Status == EReadoutStatus::Inactive);
	OV_CHECK(Readout.Notice.empty());
	OV_CHECK(BuildFlightReadout(Sim, false, 1.0, 0.0).Clock == "T-00:00:00");
	// Depois do lançamento, a contagem não importa mais.
	OV_CHECK(BuildFlightReadout(Sim, true, 1.0, 5.0).PhaseText != "CONTAGEM FINAL");
}

OV_TEST(ReadoutOnPadWaitsForLaunch)
{
	const FLaunchSimulation Sim = MakeAlcantaraFlight();
	const FFlightReadout Readout = BuildFlightReadout(Sim, false, 1.0);

	OV_CHECK(Readout.Clock == "T-00:00:00");
	OV_CHECK(Readout.PhaseText == "NA PLATAFORMA");
	OV_CHECK(Readout.Status == EReadoutStatus::Inactive);
	OV_CHECK(!Readout.Notice.empty());
	OV_CHECK(Readout.Events.empty());
	OV_CHECK(Readout.VehicleName == "Kestrel 9");
	OV_CHECK(Readout.WarpText == "1×");

	const FReadoutLine* Engines = FindLine(Readout, "Motores");
	OV_CHECK(Engines && Engines->Value == "9/9" && Engines->Status == EReadoutStatus::Inactive);

	// Sem trajetória na mesa: nada de perigeu no centro da Terra nem de inclinação igual à latitude.
	for (const char* Label : {"Apogeu", "Perigeu", "Inclinação"})
	{
		const FReadoutLine* Line = FindLine(Readout, Label);
		OV_CHECK(Line && Line->Value == "—" && Line->Status == EReadoutStatus::Inactive);
	}
	const FReadoutLine* Target = FindLine(Readout, "Órbita alvo");
	OV_CHECK(Target && Target->Value == "200");
}

OV_TEST(NominalFlightNeverLeavesGreen)
{
	FLaunchSimulation Sim = MakeAlcantaraFlight();
	while (Sim.GetOutcome() == EFlightOutcome::InFlight)
	{
		StepUntil(Sim, Sim.GetTime() + 1.0);
		const FFlightReadout Readout = BuildFlightReadout(Sim, true, 1.0);
		if (Readout.Status != EReadoutStatus::Nominal)
		{
			OV_CHECK(Readout.Status == EReadoutStatus::Nominal);
			break;
		}
	}

	const FFlightReadout Final = BuildFlightReadout(Sim, true, 1.0);
	OV_CHECK(Final.StatusText == "ÓRBITA ATINGIDA");
	OV_CHECK(Final.Events.size() >= 2);
	OV_CHECK(Final.Events.front().Text == "Decolagem");
	OV_CHECK(Final.Events.back().Text == "Inserção orbital");
}

OV_TEST(EngineOutTurnsReadoutAmber)
{
	FLaunchSimulation Sim = MakeAlcantaraFlight();
	Sim.ScheduleEngineFailure({.Time = 30.0, .StageIndex = 0, .EnginesLost = 1});
	StepUntil(Sim, 40.0);

	const FFlightReadout Readout = BuildFlightReadout(Sim, true, 10.0);
	const FReadoutLine* Engines = FindLine(Readout, "Motores");
	OV_CHECK(Engines && Engines->Value == "8/9" && Engines->Status == EReadoutStatus::Caution);
	OV_CHECK(Readout.Status == EReadoutStatus::Caution);
	OV_CHECK(Readout.StatusText == "ATENÇÃO");
	OV_CHECK(Readout.WarpText == "10×");

	bool bFailureLogged = false;
	for (const FReadoutEvent& Event : Readout.Events)
	{
		bFailureLogged |= Event.Status == EReadoutStatus::Warning && Event.Text == "Falha de motor no estágio 1: 1 perdido(s)"
			&& Event.Clock == "T+00:00:30";
	}
	OV_CHECK(bFailureLogged);
}

OV_TEST(StructuralFailureTurnsReadoutRed)
{
	FVehicleDef Fragile = ReferenceVehicles::MakeKestrel9(ReadoutTestPayloadMass);
	Fragile.MaxDynamicPressure = 10e3;
	FLaunchSimulation Sim = MakeAlcantaraFlight(Fragile);
	Sim.RunToCompletion();

	const FFlightReadout Readout = BuildFlightReadout(Sim, true, 1.0);
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::StructuralFailure);
	OV_CHECK(Readout.Status == EReadoutStatus::Warning);
	OV_CHECK(Readout.StatusText == "FALHA ESTRUTURAL");
	const FReadoutLine* Q = FindLine(Readout, "Pressão dinâmica");
	OV_CHECK(Q && Q->Status == EReadoutStatus::Warning);
}
