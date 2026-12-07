#include "CesiumEarth.h"

#include "Cesium3DTileset.h"
#include "CesiumCartographicPolygon.h"
#include "CesiumGeoreference.h"
#include "CesiumGlobeAnchorComponent.h"
#include "CesiumIonRasterOverlay.h"
#include "CesiumPolygonRasterOverlay.h"
#include "CesiumSampleHeightResult.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Orbital/MathUtil.h"

namespace CesiumEarth
{
	bool SpawnCesiumEarth(UWorld& World, const Vehicle::FLaunchSite& Site, const FBox2D& ClearArea)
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

		if (ClearArea.bIsValid)
		{
			// O relevo real em volta da plataforma sobe e desce. Onde ele passa acima do pátio, cobriria a
			// plataforma: um polígono recorta o terreno ali, e a malha da plataforma, com o talude, ocupa o lugar.
			ACesiumCartographicPolygon* Clearing = World.SpawnActor<ACesiumCartographicPolygon>();
			Clearing->GlobeAnchor->SetGeoreference(Georeference);
			TArray<FVector> Corners;
			for (const FVector2D& Corner : {ClearArea.Min, FVector2D(ClearArea.Max.X, ClearArea.Min.Y), ClearArea.Max, FVector2D(ClearArea.Min.X, ClearArea.Max.Y)})
			{
				Corners.Add(Georeference->TransformUnrealPositionToLongitudeLatitudeHeight(FVector(Corner * 100.0, 0.0)));
			}
			Clearing->SetPolygonPoints(ECesiumCoordinateReferenceSystem::LongitudeLatitudeHeight, Corners);

			UCesiumPolygonRasterOverlay* Clip = NewObject<UCesiumPolygonRasterOverlay>(Terrain, TEXT("Clearing"));
			Clip->Polygons.Add(Clearing);
			Clip->RegisterComponent();
			Terrain->AddInstanceComponent(Clip);
			UE_LOG(LogFlight, Display, TEXT("Terreno recortado sob a plataforma: x de %.0f a %.0f m, y de %.0f a %.0f m"),
				ClearArea.Min.X, ClearArea.Max.X, ClearArea.Min.Y, ClearArea.Max.Y);
		}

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

		// Por padrão, a thread do jogo prepara o quadro seguinte enquanto a de renderização ainda desenha o
		// anterior. Com o tempo acelerado, o Cesium troca tiles em massa nessa sobreposição, e a GPU trava no
		// culling do Nanite (VK_ERROR_DEVICE_LOST, Xid 109 e 31 no kernel). Sem a sobreposição, o voo a 10× e
		// a 50× chega à órbita, ao custo de uns 8% dos quadros por segundo. Veja docs/Roadmap.md, passo 6.
		// -KeepThreadLag deixa a sobreposição ligada, só para medir quanto ela custa (M2.5): não é para jogar acelerado.
		if (FParse::Param(FCommandLine::Get(), TEXT("KeepThreadLag")))
		{
			UE_LOG(LogFlight, Warning, TEXT("-KeepThreadLag: r.OneFrameThreadLag fica ligado (so para medidas; o voo acelerado pode travar a GPU)"));
		}
		else if (IConsoleVariable* ThreadLag = IConsoleManager::Get().FindConsoleVariable(TEXT("r.OneFrameThreadLag")))
		{
			ThreadLag->Set(0, ECVF_SetByCode);
		}

		UE_LOG(LogFlight, Display, TEXT("Terra do Cesium: relevo %lld e imagens %lld, origem em %.5f, %.5f"),
			WorldTerrainAssetId, BingAerialAssetId, Latitude, Longitude);
		return true;
	}
}
