#include "Vehicle/AscentPlanner.h"

#include <algorithm>
#include <cmath>
#include <vector>

#include "Orbital/MathUtil.h"

namespace Vehicle
{
	namespace
	{
		constexpr double PlannerMaxFlightTime = 3600.0; // s: um voo que não termina em uma hora não termina

		// A grade da sugestão, tirada da varredura feita com o LaunchSim para o Kestrel 9: com mais carga, o melhor
		// tombo começa mais alto; para órbitas mais altas, ele é mais lento e mais tardio. A grade cobre de 5 t a
		// 20 t e de 200 km a 800 km com folga.
		constexpr double PlannerPitchoverAltitudes[] = {100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 700.0, 1000.0, 1400.0};
		constexpr double PlannerPitchoverRatesDegrees[] = {0.25, 0.35, 0.5, 0.75, 1.0};
		// Primeiro, cada par de altura e taxa com três agressividades; depois, as melhores células com todas.
		constexpr double PlannerCoarseAggressiveness[] = {0.3, 0.6, 0.9};
		constexpr double PlannerFineAggressiveness[] = {0.2, 0.4, 0.5, 0.7, 0.8, 1.0};
		constexpr int PlannerRefinedCells = 6;
		// Quantos candidatos, dos melhores para os piores, a sugestão testa com a perda de um motor.
		constexpr int PlannerEngineOutBatch = 8;
		constexpr int PlannerEngineOutCandidates = 32;

		struct FCandidate
		{
			FAscentProfile Profile;
			FAscentPrediction Prediction;
			int Cell = 0; // índice do par de altura e taxa
			double Score = 0.0;
		};

		void RunAll(int Count, const std::function<void(int)>& Body, const FPlannerParallelFor& ParallelFor)
		{
			if (ParallelFor)
			{
				ParallelFor(Count, Body);
				return;
			}
			for (int Index = 0; Index < Count; ++Index)
			{
				Body(Index);
			}
		}

		bool CanCheckEngineOut(const FVehicleDef& Definition)
		{
			return !Definition.Stages.empty() && Definition.Stages[0].EngineCount > 1;
		}

		/** O voo nominal, até a inserção ou a falha. */
		FAscentPrediction PredictNominal(const FVehicleDef& Definition, const FLaunchSite& Site, const FAscentProfile& Profile)
		{
			FLaunchSimulation Sim(Definition, Site, Profile);
			const int LastStage = static_cast<int>(Definition.Stages.size()) - 1;

			FAscentPrediction Out;
			Orbital::FVec3 IgnitionAttitude;
			double IgnitionTime = -1.0;
			size_t SeenEvents = 0;
			while (!Sim.IsFlightOver() && Sim.GetPhase() != EFlightPhase::Orbit && Sim.GetTime() < PlannerMaxFlightTime)
			{
				Sim.Step();
				const std::vector<FFlightEvent>& Events = Sim.GetEvents();
				for (; SeenEvents < Events.size(); ++SeenEvents)
				{
					const FFlightEvent& Event = Events[SeenEvents];
					if (Event.Type == EFlightEventType::StageIgnition && Event.StageIndex == LastStage)
					{
						IgnitionAttitude = Sim.GetAttitude();
						IgnitionTime = Event.Time;
					}
				}
				if (IgnitionTime >= 0.0 && Sim.GetTime() <= IgnitionTime + PlannerUpperStageTurnWindow)
				{
					const double Cosine = std::clamp(Orbital::Dot(IgnitionAttitude, Sim.GetAttitude()), -1.0, 1.0);
					Out.UpperStageTurn = std::max(Out.UpperStageTurn, std::acos(Cosine));
				}
			}

			const FTelemetry Final = Sim.GetTelemetry();
			Out.Outcome = Sim.GetOutcome();
			Out.EndTime = Sim.GetTime();
			Out.DeltaVMargin = Out.Outcome == EFlightOutcome::OrbitAchieved ? Final.DeltaVRemaining : 0.0;
			Out.ApoapsisAltitude = Final.ApoapsisAltitude;
			Out.PeriapsisAltitude = Final.PeriapsisAltitude;
			Out.Inclination = Sim.GetLaunchPlane().Inclination;
			Out.bInclinationReachable = Sim.GetLaunchPlane().bInclinationReachable;
			for (const FFlightEvent& Event : Sim.GetEvents())
			{
				if (Event.Type == EFlightEventType::MaxQ || Event.Type == EFlightEventType::StructuralFailure)
				{
					Out.PeakDynamicPressure = std::max(Out.PeakDynamicPressure, Event.Value);
				}
			}
			return Out;
		}

		EFlightOutcome PredictEngineOut(const FVehicleDef& Definition, const FLaunchSite& Site, const FAscentProfile& Profile)
		{
			FLaunchSimulation Sim(Definition, Site, Profile);
			Sim.ScheduleEngineFailure({.Time = PlannerEngineOutTime, .StageIndex = 0, .EnginesLost = 1});
			while (!Sim.IsFlightOver() && Sim.GetPhase() != EFlightPhase::Orbit && Sim.GetTime() < PlannerMaxFlightTime)
			{
				Sim.Step();
			}
			return Sim.GetOutcome();
		}

		double Score(const FAscentPrediction& Prediction)
		{
			return Prediction.DeltaVMargin - PlannerTurnPenaltyPerDegree * Orbital::RadToDeg(Prediction.UpperStageTurn);
		}

		bool ReachesOrbit(const FAscentPrediction& Prediction)
		{
			return Prediction.Outcome == EFlightOutcome::OrbitAchieved;
		}

		void Evaluate(std::vector<FCandidate>& Candidates, size_t First, const FVehicleDef& Definition, const FLaunchSite& Site,
			const FPlannerParallelFor& ParallelFor)
		{
			const int Count = static_cast<int>(Candidates.size() - First);
			RunAll(Count, [&](int Index)
			{
				FCandidate& Candidate = Candidates[First + Index];
				Candidate.Prediction = PredictNominal(Definition, Site, Candidate.Profile);
				Candidate.Score = Score(Candidate.Prediction);
			}, ParallelFor);
		}
	}

	FAscentPrediction PredictAscent(const FVehicleDef& Definition, const FLaunchSite& Site, const FAscentProfile& Profile)
	{
		FAscentPrediction Out = PredictNominal(Definition, Site, Profile);
		if (ReachesOrbit(Out) && CanCheckEngineOut(Definition))
		{
			Out.EngineOutOutcome = PredictEngineOut(Definition, Site, Profile);
			Out.bEngineOutChecked = true;
		}
		return Out;
	}

	FAscentSuggestion SuggestAscentProfile(const FVehicleDef& Definition, const FLaunchSite& Site, const FAscentProfile& Base,
		const FPlannerParallelFor& ParallelFor)
	{
		constexpr int RateCount = static_cast<int>(std::size(PlannerPitchoverRatesDegrees));
		auto MakeCandidate = [&](int Cell, double Aggressiveness)
		{
			FCandidate Candidate;
			Candidate.Cell = Cell;
			Candidate.Profile = Base;
			Candidate.Profile.PitchoverAltitude = PlannerPitchoverAltitudes[Cell / RateCount];
			Candidate.Profile.PitchoverRate = Orbital::DegToRad(PlannerPitchoverRatesDegrees[Cell % RateCount]);
			Candidate.Profile.Aggressiveness = Aggressiveness;
			return Candidate;
		};

		// 1. A grade grossa: cada par de altura e taxa, com três agressividades.
		std::vector<FCandidate> Candidates;
		const int CellCount = static_cast<int>(std::size(PlannerPitchoverAltitudes)) * RateCount;
		for (int Cell = 0; Cell < CellCount; ++Cell)
		{
			for (const double Aggressiveness : PlannerCoarseAggressiveness)
			{
				Candidates.push_back(MakeCandidate(Cell, Aggressiveness));
			}
		}
		Evaluate(Candidates, 0, Definition, Site, ParallelFor);

		// 2. As melhores células ganham as outras agressividades: o giro do último estágio muda bastante com ela.
		std::vector<double> CellScore(CellCount, -1e300);
		for (const FCandidate& Candidate : Candidates)
		{
			if (ReachesOrbit(Candidate.Prediction))
			{
				CellScore[Candidate.Cell] = std::max(CellScore[Candidate.Cell], Candidate.Score);
			}
		}
		std::vector<int> Cells;
		for (int Cell = 0; Cell < CellCount; ++Cell)
		{
			if (CellScore[Cell] > -1e300)
			{
				Cells.push_back(Cell);
			}
		}
		std::stable_sort(Cells.begin(), Cells.end(), [&](int A, int B) { return CellScore[A] > CellScore[B]; });
		Cells.resize(std::min<size_t>(Cells.size(), PlannerRefinedCells));
		const size_t FirstFine = Candidates.size();
		for (const int Cell : Cells)
		{
			for (const double Aggressiveness : PlannerFineAggressiveness)
			{
				Candidates.push_back(MakeCandidate(Cell, Aggressiveness));
			}
		}
		Evaluate(Candidates, FirstFine, Definition, Site, ParallelFor);

		FAscentSuggestion Out;
		Out.Profile = Base;
		Out.SimulatedFlights = static_cast<int>(Candidates.size());

		// 3. Dos melhores para os piores, o primeiro que sobrevive à perda de um motor.
		std::vector<int> Ranking;
		for (int Index = 0; Index < static_cast<int>(Candidates.size()); ++Index)
		{
			if (ReachesOrbit(Candidates[Index].Prediction))
			{
				Ranking.push_back(Index);
			}
		}
		if (Ranking.empty())
		{
			Out.Prediction = PredictAscent(Definition, Site, Base);
			++Out.SimulatedFlights;
			return Out;
		}
		std::stable_sort(Ranking.begin(), Ranking.end(), [&](int A, int B) { return Candidates[A].Score > Candidates[B].Score; });
		Out.bReachesOrbit = true;

		int Chosen = Ranking.front();
		if (CanCheckEngineOut(Definition))
		{
			const int Limit = std::min<int>(static_cast<int>(Ranking.size()), PlannerEngineOutCandidates);
			bool bFound = false;
			for (int Start = 0; Start < Limit && !bFound; Start += PlannerEngineOutBatch)
			{
				const int Count = std::min(PlannerEngineOutBatch, Limit - Start);
				RunAll(Count, [&](int Index)
				{
					FCandidate& Candidate = Candidates[Ranking[Start + Index]];
					Candidate.Prediction.EngineOutOutcome = PredictEngineOut(Definition, Site, Candidate.Profile);
					Candidate.Prediction.bEngineOutChecked = true;
				}, ParallelFor);
				Out.SimulatedFlights += Count;
				for (int Index = Start; Index < Start + Count; ++Index)
				{
					if (Candidates[Ranking[Index]].Prediction.EngineOutOutcome == EFlightOutcome::OrbitAchieved)
					{
						Chosen = Ranking[Index];
						bFound = true;
						break;
					}
				}
			}
		}

		Out.Profile = Candidates[Chosen].Profile;
		Out.Prediction = Candidates[Chosen].Prediction;
		return Out;
	}
}
