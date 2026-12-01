#include "CesiumEarth.h"

#include "Cesium3DTileset.h"
#include "CesiumGeoreference.h"
#include "CesiumIonRasterOverlay.h"
#include "CesiumSampleHeightResult.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformMisc.h"
#include "Orbital/MathUtil.h"

namespace CesiumEarth
{
	bool SpawnCesiumEarth(UWorld& World, const Vehicle::FLaunchSite& Site)
	{
		const FString Token = FPlatformMisc::GetEnvironmentVariable(TEXT("CESIUM_ION_TOKEN"));
		if (Token.IsEmpty())
		{
			UE_LOG(LogFlight, Warning, TEXT("Sem CESIUM_ION_TOKEN: a Terra do Cesium fica de fora e o chao e plano."));
			return false;
		}

		ACesiumGeoreference* Georeference = World.SpawnActor<ACesiumGeoreference>();
		const double Longitude = Orbital::RadToDeg(Site.Longitude);
		const double Latitude = Orbital::RadToDeg(Site.Latitude);
		Georeference->SetOriginLongitudeLatitudeHeight(FVector(Longitude, Latitude, Site.Height));

		ACesium3DTileset* Terrain = World.SpawnActor<ACesium3DTileset>();
		Terrain->SetGeoreference(Georeference);
		Terrain->SetTilesetSource(ETilesetSource::FromCesiumIon);
		Terrain->SetIonAssetID(WorldTerrainAssetId);
		Terrain->SetIonAccessToken(Token);

		UCesiumIonRasterOverlay* Imagery = NewObject<UCesiumIonRasterOverlay>(Terrain, TEXT("Imagery"));
		Imagery->IonAssetID = BingAerialAssetId;
		Imagery->IonAccessToken = Token;
		Imagery->RegisterComponent();
		Terrain->AddInstanceComponent(Imagery);

		// A altura do terreno na plataforma, para conferir contra a altura do sítio nos dados do simulador.
		Terrain->SampleHeightMostDetailed({FVector(Longitude, Latitude, 0.0)}, FCesiumSampleHeightMostDetailedCallback::CreateLambda(
			[SiteName = Site.Name, SiteHeight = Site.Height](ACesium3DTileset*, const TArray<FCesiumSampleHeightResult>& Results, const TArray<FString>& Warnings)
			{
				for (const FString& Warning : Warnings)
				{
					UE_LOG(LogFlight, Warning, TEXT("Amostra de altura: %s"), *Warning);
				}
				if (Results.Num() == 1 && Results[0].SampleSuccess)
				{
					UE_LOG(LogFlight, Display, TEXT("Terreno em %s: %.1f m acima do elipsoide (sitio nos dados: %.1f m)"),
						UTF8_TO_TCHAR(SiteName.c_str()), Results[0].LongitudeLatitudeHeight.Z, SiteHeight);
				}
			}));

		UE_LOG(LogFlight, Display, TEXT("Terra do Cesium: relevo %lld e imagens %lld, origem em %.5f, %.5f"),
			WorldTerrainAssetId, BingAerialAssetId, Latitude, Longitude);
		return true;
	}
}
