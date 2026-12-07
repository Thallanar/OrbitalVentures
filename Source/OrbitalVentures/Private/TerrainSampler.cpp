#include "TerrainSampler.h"

#include "Cesium3DTileset.h"
#include "CesiumGeoreference.h"
#include "CesiumSampleHeightResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Misc/Paths.h"

namespace
{
	constexpr int32 SamplerBatchSize = 4096; // pontos por pedido ao Cesium
	constexpr double SamplerMetersToCentimeters = 100.0;
}

FTerrainSampler::FTerrainSampler(const FString& InOutputPath, double HalfSize, double Spacing)
	: OutputPath(InOutputPath)
{
	const int32 Count = FMath::RoundToInt32(2.0 * HalfSize / Spacing) + 1;
	Field = Terrain::FHeightfield(Count, Count, Spacing, -HalfSize, -HalfSize);
	StartTime = FPlatformTime::Seconds();
	UE_LOG(LogFlight, Display, TEXT("Amostragem do relevo: %d x %d pontos a cada %.1f m, de -%.0f a %.0f m, em %s"),
		Count, Count, Spacing, HalfSize, HalfSize, *OutputPath);
}

void FTerrainSampler::Tick(UWorld& World)
{
	if (bDone || bRequestInFlight)
	{
		return;
	}
	const int32 Total = Field.GetColumns() * Field.GetRows();
	if (NextIndex >= Total)
	{
		if (ReceivedCount >= Total)
		{
			Finish();
		}
		return;
	}

	// A Terra do jogo é o único tileset do mundo.
	TActorIterator<ACesium3DTileset> It(&World);
	ACesium3DTileset* Tileset = It ? *It : nullptr;
	ACesiumGeoreference* Georeference = Tileset ? Tileset->ResolveGeoreference() : nullptr;
	if (!Tileset || !Georeference)
	{
		UE_LOG(LogFlight, Error, TEXT("Amostragem do relevo: sem a Terra do Cesium (falta o CESIUM_ION_TOKEN?)"));
		bDone = true;
		return;
	}

	// O lote: pontos da grade no mundo do jogo, levados a longitude e latitude. A altura de partida não importa.
	const int32 First = NextIndex;
	const int32 Count = FMath::Min(SamplerBatchSize, Total - First);
	TArray<FVector> Points;
	Points.Reserve(Count);
	for (int32 Index = First; Index < First + Count; ++Index)
	{
		const double X = Field.GetOriginX() + (Index % Field.GetColumns()) * Field.GetSpacing();
		const double Y = Field.GetOriginY() + (Index / Field.GetColumns()) * Field.GetSpacing();
		FVector LongitudeLatitudeHeight = Georeference->TransformUnrealPositionToLongitudeLatitudeHeight(
			FVector(X, Y, 0.0) * SamplerMetersToCentimeters);
		LongitudeLatitudeHeight.Z = 0.0;
		Points.Add(LongitudeLatitudeHeight);
	}
	NextIndex += Count;
	bRequestInFlight = true;

	TWeakObjectPtr<ACesiumGeoreference> WeakGeoreference = Georeference;
	Tileset->SampleHeightMostDetailed(Points, FCesiumSampleHeightMostDetailedCallback::CreateLambda(
		[this, First, WeakGeoreference](ACesium3DTileset*, const TArray<FCesiumSampleHeightResult>& Results, const TArray<FString>& Warnings)
		{
			ACesiumGeoreference* Reference = WeakGeoreference.Get();
			for (int32 Offset = 0; Offset < Results.Num(); ++Offset)
			{
				const int32 Index = First + Offset;
				float Height = 0.0f;
				if (Results[Offset].SampleSuccess && Reference)
				{
					// De volta ao mundo do jogo: o Z já está no plano da plataforma, com a curvatura da Terra.
					Height = static_cast<float>(Reference->TransformLongitudeLatitudeHeightPositionToUnreal(
						Results[Offset].LongitudeLatitudeHeight).Z / SamplerMetersToCentimeters);
				}
				else
				{
					++FailedCount;
				}
				Field.Set(Index % Field.GetColumns(), Index / Field.GetColumns(), Height);
			}
			ReceivedCount += Results.Num();
			if (!Warnings.IsEmpty())
			{
				UE_LOG(LogFlight, Warning, TEXT("Amostragem do relevo: %s"), *Warnings[0]);
			}
			const int32 Percent = 100 * ReceivedCount / (Field.GetColumns() * Field.GetRows());
			if (Percent / 10 != LastReportedPercent / 10)
			{
				LastReportedPercent = Percent;
				UE_LOG(LogFlight, Display, TEXT("Amostragem do relevo: %d%% em %.0f s"), Percent, FPlatformTime::Seconds() - StartTime);
			}
			bRequestInFlight = false;
		}));
}

void FTerrainSampler::Finish()
{
	bDone = true;
	const FString FullPath = FPaths::ConvertRelativePathToFull(OutputPath);
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(FullPath), true);
	std::string Error;
	bSucceeded = FailedCount == 0 && Terrain::SaveHeightfield(Field, TCHAR_TO_UTF8(*FullPath), &Error);
	UE_LOG(LogFlight, Display, TEXT("Relevo: %d pontos em %.0f s, %d falhas; alturas de %.1f a %.1f m; na plataforma, %.2f m"),
		Field.GetColumns() * Field.GetRows(), FPlatformTime::Seconds() - StartTime, FailedCount,
		Field.MinHeight(), Field.MaxHeight(), Field.Sample(0.0, 0.0));
	if (bSucceeded)
	{
		UE_LOG(LogFlight, Display, TEXT("Relevo gravado em %s"), *FullPath);
	}
	else
	{
		UE_LOG(LogFlight, Error, TEXT("Relevo NAO gravado: %s"), FailedCount > 0 ? TEXT("houve pontos sem altura") : UTF8_TO_TCHAR(Error.c_str()));
	}
}
