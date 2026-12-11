#include "GroundPhoto.h"

#include "Cesium3DTileset.h"
#include "CesiumCamera.h"
#include "CesiumCameraManager.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Terrain/GroundClasses.h"
#include "TextureResource.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"

namespace
{
	constexpr double PhotoCaptureHeight = 200000.0; // cm acima da plataforma: a câmera ortográfica, acima de todo relevo
	constexpr double PhotoSelectionHeight = 50000.0; // m: a câmera equivalente que diz ao Cesium que detalhe carregar
	constexpr float PhotoLoaded = 99.9f;            // % do Cesium que vale como carregado
	constexpr double PhotoMinWait = 1.0;            // s: o Cesium precisa de um quadro para ver a câmera nova
	constexpr double PhotoMaxWait = 60.0;           // s: sem carregar até lá, a foto sai com o que houver
	constexpr int32 ClassMapSize = 1024;            // pixels por lado do mapa de tipos de chão: uns 4,9 m por pixel em 5 km
	constexpr double ClassMapBlur = 2.0;            // pixels do mapa (uns 10 m): as fronteiras entre os tipos ficam macias
}

FString FGroundPhoto::CachePathFor(const FString& SiteName, const FBox2D& Area, int32 Resolution)
{
	return FPaths::ProjectSavedDir() / TEXT("Cache/ChaoBase") / FString::Printf(TEXT("%s_%.0fm_%dpx.png"),
		*SiteName, FMath::Max(Area.GetSize().X, Area.GetSize().Y), Resolution);
}

UTexture* FGroundPhoto::LoadCached(const FString& Path, UTexture*& OutClasses, std::vector<uint8_t>* OutClassMap)
{
	OutClasses = nullptr;
	if (!FPaths::FileExists(Path))
	{
		return nullptr;
	}
	FImage Image;
	UTexture2D* Photo = FImageUtils::LoadImage(*Path, Image) ? MakeMippedTexture(Image) : nullptr;
	if (Photo)
	{
		OutClasses = MakeClassTexture(Image, OutClassMap);
	}
	if (Photo)
	{
		UE_LOG(LogFlight, Display, TEXT("Foto do chao: do cache, %s"), *FPaths::ConvertRelativePathToFull(Path));
	}
	return Photo;
}

FGroundPhoto::FGroundPhoto(UWorld& World, const FBox2D& InArea, int32 InResolution, const FString& InCachePath)
	: Area(InArea)
	, Resolution(InResolution)
	, CachePath(InCachePath)
{
	Texture.Reset(NewObject<UTextureRenderTarget2D>());
	Texture->RenderTargetFormat = RTF_RGBA8_SRGB;
	Texture->ClearColor = FLinearColor::Black;
	Texture->InitAutoFormat(Resolution, Resolution);
	Texture->UpdateResourceImmediate(true);

	TActorIterator<ACesium3DTileset> TilesetIt(&World);
	ACesium3DTileset* Tileset = TilesetIt ? *TilesetIt : nullptr;
	const FVector2D Center = Area.GetCenter() * 100.0;
	const double Width = FMath::Max(Area.GetSize().X, Area.GetSize().Y);

	// A câmera da foto: ortográfica, olhando para baixo, vendo só o Cesium e gravando só a cor de base. Com o pitch de
	// −90°, o alto da imagem é o +X do mundo (o leste) e a direita, o +Y (o sul).
	ASceneCapture2D* CaptureActor = World.SpawnActor<ASceneCapture2D>(FVector(Center, PhotoCaptureHeight), FRotator(-90.0, 0.0, 0.0));
	USceneCaptureComponent2D* Component = CaptureActor ? CaptureActor->GetCaptureComponent2D() : nullptr;
	if (!Component || !Tileset)
	{
		UE_LOG(LogFlight, Warning, TEXT("Foto do chao: %s"), Tileset ? TEXT("sem a camera") : TEXT("sem a Terra do Cesium"));
		bDone = true;
		return;
	}
	Component->ProjectionType = ECameraProjectionMode::Orthographic;
	Component->OrthoWidth = Width * 100.0;
	Component->CaptureSource = SCS_BaseColor;
	Component->bCaptureEveryFrame = false;
	Component->bCaptureOnMovement = false;
	Component->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Component->ShowOnlyActors.Add(Tileset);
	Component->TextureTarget = Texture.Get();
	Capture = CaptureActor;

	// O Cesium só carrega o que alguma câmera vê. Uma câmera alta e de campo estreito, do tamanho da foto, faz ele
	// carregar a área inteira com o detalhe de 4096 pixels.
	if (ACesiumCameraManager* Cameras = ACesiumCameraManager::GetDefaultCameraManager(&World))
	{
		const double FieldOfView = FMath::RadiansToDegrees(2.0 * FMath::Atan(0.5 * Width / PhotoSelectionHeight));
		ViewLocation = FVector(Center, PhotoSelectionHeight * 100.0);
		ViewFieldOfView = static_cast<float>(FieldOfView);
		const FCesiumCamera Selection(FVector2D(Resolution, Resolution), ViewLocation, FRotator(-90.0, 0.0, 0.0), FieldOfView);
		CesiumCameraId = Cameras->AddCamera(Selection);
	}
	UE_LOG(LogFlight, Display, TEXT("Foto do chao: %.0f x %.0f m em %d x %d pixels (%.2f m por pixel)"),
		Area.GetSize().X, Area.GetSize().Y, Resolution, Resolution, Width / Resolution);
}

FGroundPhoto::~FGroundPhoto() = default;

bool FGroundPhoto::Tick(UWorld& World, float DeltaSeconds)
{
	if (bDone)
	{
		return true;
	}
	Clock += DeltaSeconds;
	if (bCaptured)
	{
		// A foto saiu no fim do quadro anterior.
		FImage Image;
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(CachePath), true);
		if (FImageUtils::GetRenderTargetImage(Texture.Get(), Image))
		{
			Result.Reset(MakeMippedTexture(Image));
			ClassResult.Reset(MakeClassTexture(Image, &ClassMap));
			// Uma foto tirada antes de o Cesium terminar sai borrada em parte: ela serve para esta sessão, mas não vai
			// para o cache, e a próxima abertura tenta de novo.
			if (!bComplete)
			{
				UE_LOG(LogFlight, Warning, TEXT("Foto do chao: o Cesium nao terminou de carregar; a foto vale so para esta sessao"));
			}
			else if (FImageUtils::SaveImageByExtension(*CachePath, Image))
			{
				UE_LOG(LogFlight, Display, TEXT("Foto do chao: guardada no cache local, %s (fora do git)"), *FPaths::ConvertRelativePathToFull(CachePath));
			}
		}
		Release(World);
		bDone = true;
		return true;
	}

	TActorIterator<ACesium3DTileset> TilesetIt(&World);
	const float Progress = TilesetIt ? TilesetIt->GetLoadProgress() : 100.0f;
	if ((Progress >= PhotoLoaded && Clock >= PhotoMinWait) || Clock >= PhotoMaxWait)
	{
		if (ASceneCapture2D* CaptureActor = Capture.Get())
		{
			CaptureActor->GetCaptureComponent2D()->CaptureScene();
		}
		bCaptured = true;
		bComplete = Progress >= PhotoLoaded;
		UE_LOG(LogFlight, Display, TEXT("Foto do chao: tirada com o Cesium a %.1f%%, depois de %.1f s"), Progress, Clock);
	}
	return false;
}

void FGroundPhoto::Release(UWorld& World)
{
	if (CesiumCameraId != INDEX_NONE)
	{
		if (ACesiumCameraManager* Cameras = ACesiumCameraManager::GetDefaultCameraManager(&World))
		{
			Cameras->RemoveCamera(CesiumCameraId);
		}
		CesiumCameraId = INDEX_NONE;
	}
	if (ASceneCapture2D* CaptureActor = Capture.Get())
	{
		CaptureActor->Destroy();
	}
}

UTexture* FGroundPhoto::GetTexture() const
{
	return Result.Get();
}

int32 FGroundPhoto::GetClassMapSize()
{
	return ClassMapSize;
}

UTexture* FGroundPhoto::GetClassTexture() const
{
	return ClassResult.Get();
}

UTexture2D* FGroundPhoto::MakeTextureFromRgba(const std::vector<uint8_t>& Rgba, int32 Size, bool bSRGB)
{
	if (Size <= 0 || Rgba.size() != static_cast<size_t>(Size) * Size * 4)
	{
		return nullptr;
	}
	FImage Image(Size, Size, ERawImageFormat::BGRA8, bSRGB ? EGammaSpace::sRGB : EGammaSpace::Linear);
	for (int64 Pixel = 0; Pixel < static_cast<int64>(Size) * Size; ++Pixel)
	{
		Image.RawData[Pixel * 4 + 0] = Rgba[Pixel * 4 + 2];
		Image.RawData[Pixel * 4 + 1] = Rgba[Pixel * 4 + 1];
		Image.RawData[Pixel * 4 + 2] = Rgba[Pixel * 4 + 0];
		Image.RawData[Pixel * 4 + 3] = Rgba[Pixel * 4 + 3];
	}
	return MakeMippedTexture(Image, bSRGB);
}

UTexture2D* FGroundPhoto::MakeClassTexture(const FImage& Photo, std::vector<uint8_t>* OutClassMap)
{
	// A foto em sRGB de 8 bits, RGB, linha a linha, como Terrain::BuildGroundClassMap espera.
	FImage Bgra;
	Photo.CopyTo(Bgra, ERawImageFormat::BGRA8, EGammaSpace::sRGB);
	std::vector<uint8_t> Rgb(static_cast<size_t>(Bgra.SizeX) * Bgra.SizeY * 3);
	for (int64 Pixel = 0; Pixel < static_cast<int64>(Bgra.SizeX) * Bgra.SizeY; ++Pixel)
	{
		Rgb[Pixel * 3 + 0] = Bgra.RawData[Pixel * 4 + 2];
		Rgb[Pixel * 3 + 1] = Bgra.RawData[Pixel * 4 + 1];
		Rgb[Pixel * 3 + 2] = Bgra.RawData[Pixel * 4 + 0];
	}
	const std::vector<uint8_t> Classes = Terrain::BuildGroundClassMap(Rgb, Bgra.SizeX, Bgra.SizeY, ClassMapSize, ClassMapBlur);
	if (Classes.empty())
	{
		return nullptr;
	}
	if (OutClassMap)
	{
		*OutClassMap = Classes;
	}
	FImage Map(ClassMapSize, ClassMapSize, ERawImageFormat::BGRA8, EGammaSpace::Linear);
	for (int64 Pixel = 0; Pixel < static_cast<int64>(ClassMapSize) * ClassMapSize; ++Pixel)
	{
		Map.RawData[Pixel * 4 + 0] = Classes[Pixel * 4 + 2];
		Map.RawData[Pixel * 4 + 1] = Classes[Pixel * 4 + 1];
		Map.RawData[Pixel * 4 + 2] = Classes[Pixel * 4 + 0];
		Map.RawData[Pixel * 4 + 3] = Classes[Pixel * 4 + 3];
	}
	return MakeMippedTexture(Map, false);
}

UTexture2D* FGroundPhoto::MakeMippedTexture(const FImage& Source, bool bSRGB)
{
	FImage Image;
	Source.CopyTo(Image, ERawImageFormat::BGRA8, bSRGB ? EGammaSpace::sRGB : EGammaSpace::Linear);
	const int32 Width = Image.SizeX;
	const int32 Height = Image.SizeY;
	UTexture2D* Photo = UTexture2D::CreateTransient(Width, Height, PF_B8G8R8A8);
	if (!Photo)
	{
		return nullptr;
	}
	Photo->SRGB = bSRGB;
	// Fora da área, a leitura repete a borda: é o que a faixa do horizonte, com o mesmo material, continua.
	Photo->AddressX = TA_Clamp;
	Photo->AddressY = TA_Clamp;
	Photo->Filter = TF_Trilinear;
	FTexturePlatformData* Data = Photo->GetPlatformData();

	// O nível 0 é a foto; cada nível seguinte, a média de cada 2 × 2 pixels do anterior, até 1 × 1.
	TArray64<uint8> Level(Image.RawData);
	int32 LevelX = Width;
	int32 LevelY = Height;
	for (int32 Mip = 0;; ++Mip)
	{
		FTexture2DMipMap* MipMap = Mip == 0 ? &Data->Mips[0] : new FTexture2DMipMap(LevelX, LevelY);
		if (Mip > 0)
		{
			Data->Mips.Add(MipMap);
		}
		MipMap->SizeX = LevelX;
		MipMap->SizeY = LevelY;
		MipMap->BulkData.Lock(LOCK_READ_WRITE);
		void* Bytes = MipMap->BulkData.Realloc(Level.Num());
		FMemory::Memcpy(Bytes, Level.GetData(), Level.Num());
		MipMap->BulkData.Unlock();
		if (LevelX == 1 && LevelY == 1)
		{
			break;
		}
		const int32 NextX = FMath::Max(1, LevelX / 2);
		const int32 NextY = FMath::Max(1, LevelY / 2);
		TArray64<uint8> Next;
		Next.SetNumUninitialized(static_cast<int64>(NextX) * NextY * 4);
		for (int32 Y = 0; Y < NextY; ++Y)
		{
			for (int32 X = 0; X < NextX; ++X)
			{
				for (int32 Channel = 0; Channel < 4; ++Channel)
				{
					int32 Sum = 0;
					for (int32 DY = 0; DY < 2; ++DY)
					{
						for (int32 DX = 0; DX < 2; ++DX)
						{
							const int32 SX = FMath::Min(2 * X + DX, LevelX - 1);
							const int32 SY = FMath::Min(2 * Y + DY, LevelY - 1);
							Sum += Level[(static_cast<int64>(SY) * LevelX + SX) * 4 + Channel];
						}
					}
					Next[(static_cast<int64>(Y) * NextX + X) * 4 + Channel] = static_cast<uint8>((Sum + 2) / 4);
				}
			}
		}
		Level = MoveTemp(Next);
		LevelX = NextX;
		LevelY = NextY;
	}
	Photo->UpdateResource();
	return Photo;
}

void FGroundPhoto::GetViewPose(FVector& OutLocation, FRotator& OutRotation, float& OutFieldOfView) const
{
	OutLocation = ViewLocation;
	OutRotation = FRotator(-90.0, 0.0, 0.0);
	OutFieldOfView = ViewFieldOfView;
}
