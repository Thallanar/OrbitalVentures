#include "PreflightPlanner.h"

#include "Async/ParallelFor.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Orbital/MathUtil.h"

bool FPreflightPlanner::FPredictionKey::operator==(const FPredictionKey& Other) const
{
	return PayloadMass == Other.PayloadMass
		&& Profile.TargetAltitude == Other.Profile.TargetAltitude
		&& Profile.TargetInclination == Other.Profile.TargetInclination
		&& Profile.PitchoverAltitude == Other.Profile.PitchoverAltitude
		&& Profile.Aggressiveness == Other.Profile.Aggressiveness
		&& Profile.PitchoverRate == Other.Profile.PitchoverRate
		&& Profile.MaxAcceleration == Other.Profile.MaxAcceleration;
}

bool FPreflightPlanner::FSuggestionKey::operator==(const FSuggestionKey& Other) const
{
	return PayloadMass == Other.PayloadMass && TargetAltitude == Other.TargetAltitude && TargetInclination == Other.TargetInclination;
}

FPreflightPlanner::~FPreflightPlanner()
{
	// As tarefas só usam cópias, mas o jogo não deve fechar com elas no meio.
	if (PredictionTask.IsValid())
	{
		PredictionTask.Wait();
	}
	if (SuggestionTask.IsValid())
	{
		SuggestionTask.Wait();
	}
}

bool FPreflightPlanner::IsIdle() const
{
	return !PredictionTask.IsValid() && !SuggestionTask.IsValid()
		&& bHasPrediction && PredictionKey == WantedPrediction
		&& bHasSuggestion && SuggestionKey == WantedSuggestion;
}

void FPreflightPlanner::Collect()
{
	if (PredictionTask.IsValid() && PredictionTask.IsCompleted())
	{
		Prediction = PredictionTask.GetResult();
		PredictionKey = RunningPrediction;
		bHasPrediction = true;
		PredictionTask = {};
	}
	if (SuggestionTask.IsValid() && SuggestionTask.IsCompleted())
	{
		Suggestion = SuggestionTask.GetResult();
		SuggestionKey = RunningSuggestion;
		bHasSuggestion = true;
		SuggestionTask = {};
		UE_LOG(LogFlight, Display, TEXT("Sugestao para %.1f t, %.0f km, %.1f graus: giro a %.0f m, %.2f graus/s, agressividade %.2f; dv %.0f m/s (%d voos em %.2f s)"),
			SuggestionKey.PayloadMass / 1000.0, SuggestionKey.TargetAltitude / 1000.0, Orbital::RadToDeg(SuggestionKey.TargetInclination),
			Suggestion.Profile.PitchoverAltitude, Orbital::RadToDeg(Suggestion.Profile.PitchoverRate), Suggestion.Profile.Aggressiveness,
			Suggestion.Prediction.DeltaVMargin, Suggestion.SimulatedFlights, FPlatformTime::Seconds() - SuggestionStartTime);
	}
}

void FPreflightPlanner::Update(const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& InSite, const Vehicle::FPreflightSettings& Settings)
{
	Collect();

	WantedPrediction = {Settings.PayloadMass, Settings.Profile};
	WantedSuggestion = {Settings.PayloadMass, Settings.Profile.TargetAltitude, Settings.Profile.TargetInclination};

	if (!PredictionTask.IsValid() && !(bHasPrediction && PredictionKey == WantedPrediction))
	{
		RunningPrediction = WantedPrediction;
		PredictionTask = UE::Tasks::Launch(UE_SOURCE_LOCATION, [Definition, InSite, Profile = Settings.Profile]
		{
			return Vehicle::PredictAscent(Definition, InSite, Profile);
		});
	}

	if (!SuggestionTask.IsValid() && !(bHasSuggestion && SuggestionKey == WantedSuggestion))
	{
		RunningSuggestion = WantedSuggestion;
		SuggestionStartTime = FPlatformTime::Seconds();
		SuggestionTask = UE::Tasks::Launch(UE_SOURCE_LOCATION, [Definition, InSite, Base = Settings.Profile]
		{
			// Os voos candidatos são independentes: o ParallelFor da Unreal os divide entre os núcleos.
			const Vehicle::FPlannerParallelFor Parallel = [](int Count, const std::function<void(int)>& Body)
			{
				ParallelFor(Count, [&Body](int32 Index) { Body(Index); });
			};
			return Vehicle::SuggestAscentProfile(Definition, InSite, Base, Parallel);
		});
	}
}
