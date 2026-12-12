#include <algorithm>
#include <cmath>
#include <vector>

#include "TestHarness.h"

#include "Orbital/Constants.h"
#include "Orbital/MathUtil.h"
#include "Orbital/OrbitalElements.h"
#include "Vehicle/ReferenceVehicles.h"
#include "Vehicle/LaunchSimulation.h"

using namespace Vehicle;

namespace
{
	constexpr double LaunchTestTargetAltitude = 200e3;
	// Tolerância de entrega: ±10 km, a ordem de grandeza das tolerâncias de injeção de contratos reais.
	constexpr double LaunchTestAltitudeTolerance = 10e3;

	double CapeLatitudeDegrees()
	{
		return Orbital::RadToDeg(ReferenceVehicles::MakeCapeCanaveral().Latitude);
	}

	FAscentProfile MakeProfile(double InclinationDegrees)
	{
		FAscentProfile Ascent;
		Ascent.TargetAltitude = LaunchTestTargetAltitude;
		Ascent.TargetInclination = Orbital::DegToRad(InclinationDegrees);
		return Ascent;
	}

	FLaunchSimulation RunLaunch(double PayloadMass, const FAscentProfile& Ascent, const std::vector<FEngineFailure>& Failures = {})
	{
		FLaunchSimulation Sim(ReferenceVehicles::MakeKestrel9(PayloadMass), ReferenceVehicles::MakeCapeCanaveral(), Ascent);
		for (const FEngineFailure& Failure : Failures)
		{
			Sim.ScheduleEngineFailure(Failure);
		}
		Sim.RunToCompletion();
		return Sim;
	}

	const FFlightEvent* FindEvent(const FLaunchSimulation& Sim, EFlightEventType Type, int Stage = -1)
	{
		for (const FFlightEvent& Event : Sim.GetEvents())
		{
			if (Event.Type == Type && (Stage < 0 || Event.StageIndex == Stage))
			{
				return &Event;
			}
		}
		return nullptr;
	}
}

OV_TEST(NominalLaunchReachesTargetOrbit)
{
	const FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(CapeLatitudeDegrees()));
	const FTelemetry Final = Sim.GetTelemetry();

	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK_NEAR(Final.PeriapsisAltitude, LaunchTestTargetAltitude, LaunchTestAltitudeTolerance);
	OV_CHECK_NEAR(Final.ApoapsisAltitude, LaunchTestTargetAltitude, LaunchTestAltitudeTolerance);
	OV_CHECK_NEAR(Orbital::RadToDeg(Final.Inclination), CapeLatitudeDegrees(), 0.05);
	OV_CHECK(Final.DeltaVRemaining > 0.0);
}

OV_TEST(NominalLaunchEventsHappenInOrder)
{
	const FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(CapeLatitudeDegrees()));
	const FFlightEvent* Liftoff = FindEvent(Sim, EFlightEventType::Liftoff);
	const FFlightEvent* MaxQ = FindEvent(Sim, EFlightEventType::MaxQ);
	const FFlightEvent* BoosterCutoff = FindEvent(Sim, EFlightEventType::StageCutoff, 0);
	const FFlightEvent* Separation = FindEvent(Sim, EFlightEventType::StageSeparation, 0);
	const FFlightEvent* UpperIgnition = FindEvent(Sim, EFlightEventType::StageIgnition, 1);
	const FFlightEvent* Fairing = FindEvent(Sim, EFlightEventType::FairingJettison);
	const FFlightEvent* Insertion = FindEvent(Sim, EFlightEventType::OrbitInsertion);

	OV_CHECK(Liftoff && MaxQ && BoosterCutoff && Separation && UpperIgnition && Fairing && Insertion);
	if (!(Liftoff && MaxQ && BoosterCutoff && Separation && UpperIgnition && Fairing && Insertion))
	{
		return;
	}

	OV_CHECK(Liftoff->Time < MaxQ->Time);
	OV_CHECK(MaxQ->Time < BoosterCutoff->Time);
	OV_CHECK(BoosterCutoff->Time <= Separation->Time);
	OV_CHECK(Separation->Time < UpperIgnition->Time);
	// A troca de estágio em três tempos: o estágio vazio fica preso 2 s depois do corte, e o seguinte acende 4 s
	// depois da separação.
	OV_CHECK_NEAR(Separation->Time - BoosterCutoff->Time, 2.0, FLaunchSimulation::FixedTimeStep);
	OV_CHECK_NEAR(UpperIgnition->Time - Separation->Time, 4.0, FLaunchSimulation::FixedTimeStep);
	OV_CHECK(UpperIgnition->Time < Insertion->Time);
	OV_CHECK(Fairing->Time < Insertion->Time);

	// Lançadores desta classe passam pelo max-Q com dezenas de kPa, cerca de um minuto após a decolagem.
	OV_CHECK(MaxQ->Value > 25e3 && MaxQ->Value < 50e3);
	OV_CHECK(MaxQ->Time > 40.0 && MaxQ->Time < 90.0);

	const std::vector<FFlightEvent>& Events = Sim.GetEvents();
	for (size_t Index = 1; Index < Events.size(); ++Index)
	{
		OV_CHECK(Events[Index - 1].Time <= Events[Index].Time);
	}
}

OV_TEST(IssInclinationLaunch)
{
	const FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(51.6));
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK_NEAR(Orbital::RadToDeg(Sim.GetTelemetry().Inclination), 51.6, 0.05);
}

OV_TEST(AlcantaraReachesInclinationsTheCapeCannot)
{
	FAscentProfile Ascent;
	Ascent.TargetAltitude = LaunchTestTargetAltitude;
	Ascent.TargetInclination = Orbital::DegToRad(5.0);

	// 5° está abaixo da latitude do Cabo (28,56°), mas acima da de Alcântara (2,32°).
	const FLaunchSimulation FromCape(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeCapeCanaveral(), Ascent);
	OV_CHECK(!FromCape.GetLaunchPlane().bInclinationReachable);

	FLaunchSimulation FromAlcantara(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeAlcantara(), Ascent);
	OV_CHECK(FromAlcantara.GetLaunchPlane().bInclinationReachable);
	FromAlcantara.RunToCompletion();
	OV_CHECK(FromAlcantara.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK_NEAR(Orbital::RadToDeg(FromAlcantara.GetTelemetry().Inclination), 5.0, 0.05);
}

OV_TEST(EngineOutDuringBoostStillReachesOrbit)
{
	const FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	const FLaunchSimulation Nominal = RunLaunch(10000.0, Ascent);
	const FLaunchSimulation Failed = RunLaunch(10000.0, Ascent, {{60.0, 0, 1}});

	OV_CHECK(Failed.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK(FindEvent(Failed, EFlightEventType::EngineFailure, 0) != nullptr);

	// Com menos empuxo, o primeiro estágio leva mais tempo para queimar o mesmo propelente.
	const FFlightEvent* NominalCutoff = FindEvent(Nominal, EFlightEventType::StageCutoff, 0);
	const FFlightEvent* FailedCutoff = FindEvent(Failed, EFlightEventType::StageCutoff, 0);
	OV_CHECK(NominalCutoff && FailedCutoff && NominalCutoff->Time < FailedCutoff->Time);
}

OV_TEST(EngineOutAtLiftoffStillReachesOrbit)
{
	const FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(CapeLatitudeDegrees()), {{1.0, 0, 1}});
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::OrbitAchieved);
}

OV_TEST(LosingTwoEnginesAtLiftoffLosesTheMission)
{
	const FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(CapeLatitudeDegrees()), {{1.0, 0, 2}});
	OV_CHECK(Sim.GetOutcome() != EFlightOutcome::OrbitAchieved);
}

OV_TEST(AggressiveEarlyPitchoverBreaksTheStructure)
{
	FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	// Um tombo forte, logo cedo e pedido de uma vez: o foguete deita no ar denso e a estrutura não aguenta.
	Ascent.PitchoverAltitude = 300.0;
	Ascent.Aggressiveness = 1.0;
	Ascent.PitchoverRate = 0.0;
	const FLaunchSimulation Sim = RunLaunch(10000.0, Ascent);

	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::StructuralFailure);
	const FFlightEvent* Failure = FindEvent(Sim, EFlightEventType::StructuralFailure);
	OV_CHECK(Failure && Failure->Value > ReferenceVehicles::MakeKestrel9(0.0).MaxDynamicPressure);
}

OV_TEST(TimidProfileWastesPropellantAgainstGravity)
{
	// O empurrão mínimo, começando tarde: o foguete sobe reto demais e gasta o propelente contra a gravidade.
	FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	Ascent.PitchoverAltitude = 1000.0;
	Ascent.Aggressiveness = 0.0;
	const FLaunchSimulation Sim = RunLaunch(10000.0, Ascent);
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::PropellantExhausted);
}

OV_TEST(PayloadMassLimitsTheVehicle)
{
	const FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	OV_CHECK(RunLaunch(20000.0, Ascent).GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK(RunLaunch(30000.0, Ascent).GetOutcome() == EFlightOutcome::PropellantExhausted);
}

OV_TEST(DeltaVRemainingMatchesRocketEquationAtLiftoff)
{
	const FVehicleDef Definition = ReferenceVehicles::MakeKestrel9(10000.0);
	const FLaunchSimulation Sim(Definition, ReferenceVehicles::MakeCapeCanaveral(), MakeProfile(CapeLatitudeDegrees()));

	const FStageDef& Booster = Definition.Stages[0];
	const FStageDef& Upper = Definition.Stages[1];
	const double G0 = Orbital::Constants::StandardGravity;
	const double UpperMass = Upper.DryMass + Upper.PropellantMass + Definition.PayloadMass + Definition.FairingMass;
	const double LiftoffMass = UpperMass + Booster.DryMass + Booster.PropellantMass;
	const double Expected = Booster.Engine.VacuumIsp * G0 * std::log(LiftoffMass / (LiftoffMass - Booster.PropellantMass))
		+ Upper.Engine.VacuumIsp * G0 * std::log(UpperMass / (UpperMass - Upper.PropellantMass));

	OV_CHECK_NEAR(Sim.GetTelemetry().DeltaVRemaining, Expected, 1e-6);
}

OV_TEST(TimeWarpDoesNotChangeTheFlight)
{
	const FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	FLaunchSimulation RealTime(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeCapeCanaveral(), Ascent);
	FLaunchSimulation Warped(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeCapeCanaveral(), Ascent);

	// 300 s em blocos de 5 s contra quadros de 60 Hz: atravessa a separação de estágios.
	for (int Chunk = 0; Chunk < 60; ++Chunk)
	{
		Warped.Advance(5.0);
	}
	while (RealTime.GetStepCount() < Warped.GetStepCount())
	{
		RealTime.Advance(1.0 / 60.0);
	}

	OV_CHECK(RealTime.GetStepCount() == Warped.GetStepCount());
	OV_CHECK(RealTime.GetStepCount() == 6000);
	const Orbital::FStateVector& A = RealTime.GetState();
	const Orbital::FStateVector& B = Warped.GetState();
	OV_CHECK(A.Position.X == B.Position.X && A.Position.Y == B.Position.Y && A.Position.Z == B.Position.Z);
	OV_CHECK(A.Velocity.X == B.Velocity.X && A.Velocity.Y == B.Velocity.Y && A.Velocity.Z == B.Velocity.Z);
	OV_CHECK(RealTime.GetEvents().size() == Warped.GetEvents().size());
}

OV_TEST(AdvanceStopsWhereTheFlightEnds)
{
	// Com o tempo acelerado, um quadro executa muitos passos. O voo termina num deles, e quem chama precisa ver o
	// estado desse instante, como o LaunchSim vê: é o que o resumo do jogo compara com ele.
	const FAscentProfile Ascent = MakeProfile(CapeLatitudeDegrees());
	FLaunchSimulation Sim(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeCapeCanaveral(), Ascent);
	constexpr double Chunk = 7.0; // não é múltiplo do intervalo da soltura: o fim cai no meio de um bloco
	int Chunks = 0;
	while (!Sim.IsFlightOver())
	{
		Sim.Advance(Chunk);
		++Chunks;
	}
	OV_CHECK(Sim.GetEvents().back().Type == EFlightEventType::PayloadSeparation);
	OV_CHECK(Sim.GetTime() == Sim.GetEvents().back().Time);

	// O resto do bloco não se perde: a chamada seguinte executa os passos que faltaram, e a conta fecha.
	Sim.Advance(0.0);
	const int64_t Expected = static_cast<int64_t>(std::floor(Chunks * Chunk / FLaunchSimulation::FixedTimeStep + 1e-6));
	OV_CHECK(Sim.GetStepCount() == Expected);
}

OV_TEST(PayloadSeparatesAfterInsertionAndTheStageKeepsOrbiting)
{
	FLaunchSimulation Sim = RunLaunch(10000.0, MakeProfile(CapeLatitudeDegrees()));
	const FFlightEvent* Insertion = FindEvent(Sim, EFlightEventType::OrbitInsertion);
	const FFlightEvent* Release = FindEvent(Sim, EFlightEventType::PayloadSeparation);
	OV_CHECK(Insertion && Release);
	if (!(Insertion && Release))
	{
		return;
	}

	// A soltura vem no intervalo dos dados depois da inserção, e é aí que o voo acaba.
	OV_CHECK_NEAR(Release->Time - Insertion->Time, Sim.GetDefinition().PayloadSeparationDelay, FLaunchSimulation::FixedTimeStep);
	OV_CHECK(Sim.IsFlightOver());
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK(Sim.GetPhase() == EFlightPhase::Orbit);

	// Sem a carga, a massa é a do 2º estágio com o propelente que sobrou.
	const FTelemetry AfterRelease = Sim.GetTelemetry();
	OV_CHECK(!AfterRelease.bPayloadAttached);
	OV_CHECK(AfterRelease.Mass < Sim.GetDefinition().Stages.back().DryMass + Sim.GetDefinition().Stages.back().PropellantMass);

	// Uma volta inteira depois, o estágio ainda está na mesma órbita: a energia quase não muda (só o arrasto
	// tênue a 200 km) e a altitude fica entre o perigeu e o apogeu, com a folga do achatamento da Terra.
	const double Mu = Orbital::Constants::Earth::Mu;
	const double EnergyBefore = Orbital::SpecificOrbitalEnergy(Sim.GetState(), Mu);
	const double Period = Orbital::OrbitalPeriod(-Mu / (2.0 * EnergyBefore), Mu);
	const double Start = Sim.GetTime();
	double LowestAltitude = AfterRelease.Altitude;
	double HighestAltitude = AfterRelease.Altitude;
	while (Sim.GetTime() < Start + Period)
	{
		Sim.Step();
		LowestAltitude = std::min(LowestAltitude, Sim.GetTelemetry().Altitude);
		HighestAltitude = std::max(HighestAltitude, Sim.GetTelemetry().Altitude);
	}
	OV_CHECK(Sim.GetTime() >= Start + Period - 1e-6);
	OV_CHECK(std::abs(Orbital::SpecificOrbitalEnergy(Sim.GetState(), Mu) / EnergyBefore - 1.0) < 1e-4);
	OV_CHECK(LowestAltitude > AfterRelease.PeriapsisAltitude - 25e3);
	OV_CHECK(HighestAltitude < AfterRelease.ApoapsisAltitude + 25e3);
	OV_CHECK(Sim.GetEvents().back().Type == EFlightEventType::PayloadSeparation);
}

OV_TEST(WithoutPayloadTheFlightEndsAtInsertion)
{
	const FLaunchSimulation Sim = RunLaunch(0.0, MakeProfile(CapeLatitudeDegrees()));
	OV_CHECK(Sim.GetOutcome() == EFlightOutcome::OrbitAchieved);
	OV_CHECK(Sim.IsFlightOver());
	OV_CHECK(FindEvent(Sim, EFlightEventType::PayloadSeparation) == nullptr);
	OV_CHECK(Sim.GetEvents().back().Type == EFlightEventType::OrbitInsertion);
}

OV_TEST(TheFirstStageTipsOverGently)
{
	// O perfil padrão tomba o foguete devagar logo acima da torre, e o giro gravitacional segue na mesma
	// toada: em nenhum segundo do voo do 1º estágio o nariz cai mais que 1°.
	FLaunchSimulation Sim(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeAlcantara(),
		MakeProfile(Orbital::RadToDeg(std::abs(ReferenceVehicles::MakeAlcantara().Latitude))));
	double PreviousPitch = Sim.GetTelemetry().PitchAngle;
	double FastestTip = 0.0;
	while (Sim.GetTime() < 150.0 && !Sim.IsFlightOver())
	{
		Sim.Advance(1.0);
		const double Pitch = Sim.GetTelemetry().PitchAngle;
		FastestTip = std::max(FastestTip, PreviousPitch - Pitch);
		PreviousPitch = Pitch;
	}
	OV_CHECK(FastestTip > Orbital::DegToRad(0.5));
	OV_CHECK(FastestTip < Orbital::DegToRad(1.0));

	const FFlightEvent* Pitchover = FindEvent(Sim, EFlightEventType::PitchoverStart);
	OV_CHECK(Pitchover && Pitchover->Time < 15.0);
}

OV_TEST(WindChangesTheAirLoadsButStillReachesOrbit)
{
	// Um lançamento para leste com vento de leste em altitude (contra) e de oeste (a favor): o ar contra o foguete
	// aumenta a pressão dinâmica no Max-Q, o a favor diminui, e os dois ainda chegam à órbita.
	const auto Fly = [](double FromDeg)
	{
		FLaunchSimulation Sim(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeAlcantara(), MakeProfile(2.3));
		Weather::FWindProfile Wind;
		Wind.SurfaceMs = 5.0;
		Wind.SurfaceFromDeg = FromDeg;
		Wind.UpperMs = 25.0;
		Wind.UpperFromDeg = FromDeg;
		Sim.SetWind(Wind);
		Sim.RunToCompletion();
		return Sim;
	};
	const FLaunchSimulation Head = Fly(90.0), Tail = Fly(270.0);
	FLaunchSimulation Calm(ReferenceVehicles::MakeKestrel9(10000.0), ReferenceVehicles::MakeAlcantara(), MakeProfile(2.3));
	Calm.RunToCompletion();
	const FFlightEvent* QHead = FindEvent(Head, EFlightEventType::MaxQ);
	const FFlightEvent* QTail = FindEvent(Tail, EFlightEventType::MaxQ);
	const FFlightEvent* QCalm = FindEvent(Calm, EFlightEventType::MaxQ);
	OV_CHECK(QHead && QTail && QCalm);
	if (QHead && QTail && QCalm)
	{
		OV_CHECK(QHead->Value > QCalm->Value + 1000.0);
		OV_CHECK(QTail->Value < QCalm->Value - 1000.0);
	}
	OV_CHECK(Head.GetOutcome() == EFlightOutcome::OrbitAchieved && Tail.GetOutcome() == EFlightOutcome::OrbitAchieved);
}
