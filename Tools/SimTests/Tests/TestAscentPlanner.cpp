#include <algorithm>
#include <cmath>
#include <functional>
#include <thread>
#include <vector>

#include "TestHarness.h"

#include "Orbital/MathUtil.h"
#include "Vehicle/AscentPlanner.h"
#include "Vehicle/LaunchSimulation.h"
#include "Vehicle/PreflightReadout.h"
#include "Vehicle/ReferenceVehicles.h"

using namespace Vehicle;

namespace
{
	/** Os voos da sugestão divididos entre os núcleos, como o ParallelFor da Unreal faz no jogo. */
	void ThreadedFor(int Count, const std::function<void(int)>& Body)
	{
		const int Threads = std::max(1, std::min<int>(Count, static_cast<int>(std::thread::hardware_concurrency())));
		std::vector<std::thread> Workers;
		for (int Worker = 0; Worker < Threads; ++Worker)
		{
			Workers.emplace_back([&, Worker]
			{
				for (int Index = Worker; Index < Count; Index += Threads)
				{
					Body(Index);
				}
			});
		}
		for (std::thread& Thread : Workers)
		{
			Thread.join();
		}
	}

	FAscentProfile AlcantaraEastProfile()
	{
		FAscentProfile Profile;
		Profile.TargetInclination = std::abs(ReferenceVehicles::MakeAlcantara().Latitude);
		return Profile;
	}

	FAscentSuggestion SuggestAtAlcantara(double PayloadMass, const FAscentProfile& Base = AlcantaraEastProfile())
	{
		return SuggestAscentProfile(ReferenceVehicles::MakeKestrel9(PayloadMass), ReferenceVehicles::MakeAlcantara(), Base, ThreadedFor);
	}

	const FReadoutLine* FindLine(const FPreflightReadout& Readout, const char* Label)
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

OV_TEST(PredictionIsTheFlightItself)
{
	// A previsão não é uma estimativa: é o mesmo voo que o jogo executa, até a inserção.
	const FVehicleDef Kestrel = ReferenceVehicles::MakeKestrel9(10000.0);
	const FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	const FAscentProfile Profile = AlcantaraEastProfile();
	const FAscentPrediction Prediction = PredictAscent(Kestrel, Site, Profile);

	FLaunchSimulation Sim(Kestrel, Site, Profile);
	double InsertionTime = -1.0;
	double DeltaVAtInsertion = 0.0;
	while (!Sim.IsFlightOver())
	{
		Sim.Step();
		if (InsertionTime < 0.0 && Sim.GetPhase() == EFlightPhase::Orbit)
		{
			InsertionTime = Sim.GetTime();
			DeltaVAtInsertion = Sim.GetTelemetry().DeltaVRemaining;
		}
	}
	double MaxQ = 0.0;
	for (const FFlightEvent& Event : Sim.GetEvents())
	{
		if (Event.Type == EFlightEventType::MaxQ)
		{
			MaxQ = Event.Value;
		}
	}

	OV_CHECK(Prediction.Outcome == EFlightOutcome::OrbitAchieved);
	OV_CHECK(Prediction.EndTime == InsertionTime);
	OV_CHECK(Prediction.DeltaVMargin == DeltaVAtInsertion);
	OV_CHECK(Prediction.PeakDynamicPressure == MaxQ);
	OV_CHECK(Prediction.bEngineOutChecked && Prediction.EngineOutOutcome == EFlightOutcome::OrbitAchieved);
	// O perfil afinado à mão deixa o 2º estágio quase na direção certa: ele corrige só uns 2°.
	OV_CHECK(Orbital::RadToDeg(Prediction.UpperStageTurn) < 3.0);
}

OV_TEST(PredictionReportsTheFailure)
{
	// O tombo que quebra a estrutura: a previsão diz quando e com que pressão, e não confere a perda de motor.
	FAscentProfile Profile = AlcantaraEastProfile();
	Profile.PitchoverAltitude = 300.0;
	Profile.Aggressiveness = 1.0;
	Profile.PitchoverRate = 0.0;
	const FVehicleDef Kestrel = ReferenceVehicles::MakeKestrel9(10000.0);
	const FAscentPrediction Prediction = PredictAscent(Kestrel, ReferenceVehicles::MakeAlcantara(), Profile);

	OV_CHECK(Prediction.Outcome == EFlightOutcome::StructuralFailure);
	OV_CHECK(Prediction.PeakDynamicPressure > Kestrel.MaxDynamicPressure);
	OV_CHECK(Prediction.DeltaVMargin == 0.0);
	OV_CHECK(!Prediction.bEngineOutChecked);
}

OV_TEST(SuggestionFindsTheHandTunedProfile)
{
	// O perfil padrão foi afinado à mão com o LaunchSim para 10 t; a busca chega a ele sozinha.
	const FAscentSuggestion Suggestion = SuggestAtAlcantara(10000.0);
	OV_CHECK(Suggestion.bReachesOrbit);
	OV_CHECK_NEAR(Suggestion.Profile.PitchoverAltitude, 200.0, 1e-9);
	OV_CHECK_NEAR(Orbital::RadToDeg(Suggestion.Profile.PitchoverRate), 0.75, 1e-9);
	OV_CHECK_NEAR(Suggestion.Profile.Aggressiveness, 0.6, 1e-9);
}

OV_TEST(SuggestionAdaptsToThePayload)
{
	// Com mais carga, o foguete sobe mais devagar, e o tombo precisa começar mais alto para o 2º estágio receber o
	// voo na direção certa. Em todos os casos, a sugestão sobrevive à perda de um motor e quase não gira o 2º estágio.
	const FAscentSuggestion Light = SuggestAtAlcantara(5000.0);
	const FAscentSuggestion Heavy = SuggestAtAlcantara(15000.0);
	const FAscentSuggestion Heavier = SuggestAtAlcantara(20000.0);

	OV_CHECK(Light.Profile.PitchoverAltitude < 200.0);
	OV_CHECK(Heavy.Profile.PitchoverAltitude > 200.0);
	OV_CHECK(Heavier.Profile.PitchoverAltitude > Heavy.Profile.PitchoverAltitude);
	for (const FAscentSuggestion* Suggestion : {&Light, &Heavy, &Heavier})
	{
		OV_CHECK(Suggestion->Prediction.Outcome == EFlightOutcome::OrbitAchieved);
		OV_CHECK(Suggestion->Prediction.EngineOutOutcome == EFlightOutcome::OrbitAchieved);
		OV_CHECK(Orbital::RadToDeg(Suggestion->Prediction.UpperStageTurn) < 3.0);
	}

	// Com o perfil de 10 t, 15 t chegam à órbita, mas o 2º estágio corrige muito mais.
	const FAscentPrediction Fixed = PredictAscent(ReferenceVehicles::MakeKestrel9(15000.0), ReferenceVehicles::MakeAlcantara(), AlcantaraEastProfile());
	OV_CHECK(Orbital::RadToDeg(Fixed.UpperStageTurn) > 10.0);
}

OV_TEST(SuggestionKeepsTheTargetOrbit)
{
	FAscentProfile Base = AlcantaraEastProfile();
	Base.TargetAltitude = 500e3;
	const FAscentSuggestion Suggestion = SuggestAtAlcantara(10000.0, Base);
	OV_CHECK(Suggestion.bReachesOrbit);
	OV_CHECK(Suggestion.Profile.TargetAltitude == Base.TargetAltitude);
	OV_CHECK(Suggestion.Profile.TargetInclination == Base.TargetInclination);
	OV_CHECK(Suggestion.Profile.MaxAcceleration == Base.MaxAcceleration);
	OV_CHECK_NEAR(Suggestion.Prediction.PeriapsisAltitude, 500e3, 10e3);
}

OV_TEST(SuggestionAdmitsWhenNoProfileReachesOrbit)
{
	// 30 t passam do que o Kestrel 9 leva a 200 km: nenhum perfil resolve, e a sugestão devolve o perfil que recebeu.
	FAscentProfile Base = AlcantaraEastProfile();
	Base.PitchoverAltitude = 350.0;
	const FAscentSuggestion Suggestion = SuggestAtAlcantara(30000.0, Base);
	OV_CHECK(!Suggestion.bReachesOrbit);
	OV_CHECK(Suggestion.Profile.PitchoverAltitude == 350.0);
	OV_CHECK(Suggestion.Prediction.Outcome != EFlightOutcome::OrbitAchieved);
}

OV_TEST(SuggestionDoesNotDependOnTheThreads)
{
	// Em paralelo ou em série, os mesmos voos dão a mesma resposta.
	const FVehicleDef Kestrel = ReferenceVehicles::MakeKestrel9(15000.0);
	const FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	const FAscentSuggestion Serial = SuggestAscentProfile(Kestrel, Site, AlcantaraEastProfile());
	const FAscentSuggestion Parallel = SuggestAscentProfile(Kestrel, Site, AlcantaraEastProfile(), ThreadedFor);
	OV_CHECK(Serial.Profile.PitchoverAltitude == Parallel.Profile.PitchoverAltitude);
	OV_CHECK(Serial.Profile.PitchoverRate == Parallel.Profile.PitchoverRate);
	OV_CHECK(Serial.Profile.Aggressiveness == Parallel.Profile.Aggressiveness);
	OV_CHECK(Serial.Prediction.DeltaVMargin == Parallel.Prediction.DeltaVMargin);
	OV_CHECK(Serial.SimulatedFlights == Parallel.SimulatedFlights);
}

OV_TEST(SingleEngineBoosterSkipsTheEngineOutCheck)
{
	// Com um motor só no 1º estágio, perder um motor é perder o voo: não há margem a conferir.
	FVehicleDef Vehicle = ReferenceVehicles::MakeKestrel9(10000.0);
	Vehicle.Stages[0].EngineCount = 1;
	Vehicle.Stages[0].Engine.VacuumThrust *= 9.0;
	const FAscentPrediction Prediction = PredictAscent(Vehicle, ReferenceVehicles::MakeAlcantara(), AlcantaraEastProfile());
	OV_CHECK(!Prediction.bEngineOutChecked);
}

OV_TEST(PreflightFieldsSnapAndClamp)
{
	const FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	FPreflightSettings Settings = MakeDefaultPreflightSettings(Site, 10000.0);
	OV_CHECK(Settings.bFollowSuggestion);

	SetPreflightValue(Settings, EPreflightField::Payload, 12.3, Site);
	OV_CHECK_NEAR(Settings.PayloadMass, 12500.0, 1e-9);
	SetPreflightValue(Settings, EPreflightField::TargetAltitude, 5000.0, Site);
	OV_CHECK_NEAR(Settings.Profile.TargetAltitude, 1000e3, 1e-6);

	// A inclinação não desce abaixo da latitude de Alcântara, mas chega nela.
	SetPreflightValue(Settings, EPreflightField::TargetInclination, 0.0, Site);
	OV_CHECK_NEAR(Settings.Profile.TargetInclination, std::abs(Site.Latitude), 1e-12);

	// Carga e órbita não tiram o perfil da sugestão; o perfil, sim.
	OV_CHECK(Settings.bFollowSuggestion);
	SetPreflightValue(Settings, EPreflightField::Aggressiveness, 26.0, Site);
	OV_CHECK(!Settings.bFollowSuggestion);
	OV_CHECK_NEAR(Settings.Profile.Aggressiveness, 0.6, 1e-12);
	OV_CHECK_NEAR(GetPreflightValue(Settings, EPreflightField::Aggressiveness), 26.0, 1e-9);

	SetPreflightValue(Settings, EPreflightField::PitchoverRate, 0.77, Site);
	OV_CHECK_NEAR(Orbital::RadToDeg(Settings.Profile.PitchoverRate), 0.75, 1e-9);
}

OV_TEST(PreflightReadoutShowsTheVerdict)
{
	const FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	const FVehicleDef Kestrel = ReferenceVehicles::MakeKestrel9(10000.0);
	const FPreflightSettings Settings = MakeDefaultPreflightSettings(Site, 10000.0);

	// Antes de as contas terminarem, nada é afirmado.
	const FPreflightReadout Waiting = BuildPreflightReadout(Kestrel, Site, Settings, nullptr, nullptr);
	OV_CHECK(Waiting.VerdictStatus == EReadoutStatus::Inactive);
	OV_CHECK(FindLine(Waiting, "Δv que sobra") && FindLine(Waiting, "Δv que sobra")->Value == "…");
	OV_CHECK(Waiting.FieldSuggested[static_cast<int>(EPreflightField::PitchoverAltitude)].empty());

	// O voo padrão: tudo verde.
	const FAscentPrediction Nominal = PredictAscent(Kestrel, Site, Settings.Profile);
	const FAscentSuggestion Suggestion = SuggestAtAlcantara(10000.0);
	const FPreflightReadout Ready = BuildPreflightReadout(Kestrel, Site, Settings, &Nominal, &Suggestion);
	OV_CHECK(Ready.VerdictStatus == EReadoutStatus::Nominal);
	OV_CHECK(Ready.Title == "Kestrel 9 · 10,0 t · Alcântara");
	OV_CHECK(Ready.FieldValues[static_cast<int>(EPreflightField::TargetAltitude)] == "200");
	OV_CHECK(Ready.FieldValues[static_cast<int>(EPreflightField::TargetInclination)] == "2,3");
	OV_CHECK(Ready.FieldSuggested[static_cast<int>(EPreflightField::PitchoverAltitude)] == "200");
	OV_CHECK(Ready.FieldSuggested[static_cast<int>(EPreflightField::Payload)].empty());
	OV_CHECK(FindLine(Ready, "Perda de 1 motor")->Value == "SUPORTA");

	// 15 t com o perfil de 10 t: chega à órbita, mas o giro do 2º estágio fica em atenção.
	const FVehicleDef Heavy = ReferenceVehicles::MakeKestrel9(15000.0);
	const FAscentPrediction Untuned = PredictAscent(Heavy, Site, Settings.Profile);
	const FPreflightReadout Caution = BuildPreflightReadout(Heavy, Site, Settings, &Untuned, nullptr);
	OV_CHECK(Caution.VerdictStatus == EReadoutStatus::Caution);
	OV_CHECK(FindLine(Caution, "Giro do 2º estágio")->Status == EReadoutStatus::Caution);

	// Pesado demais: vermelho, com o motivo.
	const FVehicleDef TooHeavy = ReferenceVehicles::MakeKestrel9(30000.0);
	const FAscentPrediction Failed = PredictAscent(TooHeavy, Site, Settings.Profile);
	const FPreflightReadout Red = BuildPreflightReadout(TooHeavy, Site, Settings, &Failed, nullptr);
	OV_CHECK(Red.VerdictStatus == EReadoutStatus::Warning);
	OV_CHECK(Red.Verdict.find("propelente") != std::string::npos);
}
