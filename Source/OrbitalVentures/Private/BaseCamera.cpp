#include "BaseCamera.h"

#include "Cesium3DTileset.h"
#include "CollisionQueryParams.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
	// Graus de giro e de inclinação por unidade do eixo do mouse, arrastando com o botão do meio. Ajustável no console
	// (e, mais tarde, nas opções). O primeiro valor, 1,2, era duro demais: o usuário pediu mais sensibilidade.
	TAutoConsoleVariable<float> CVarBaseLookSensitivity(
		TEXT("ov.BaseLookSensitivity"), 3.0f,
		TEXT("Sensibilidade do mouse na camera da base: graus de giro e de inclinacao por unidade do mouse (padrao 3)."));

	constexpr double BaseMinHeight = 30.0;      // m: a altura mais baixa da inclinação típica e do percurso
	constexpr double BaseMaxHeight = 20000.0;   // m
	constexpr double BaseMinDistance = 30.0;    // m do olho ao ponto olhado, com o zoom todo
	constexpr double BaseMaxDistance = 25000.0;
	constexpr double BaseZoomStep = 0.85;       // cada clique da roda
	constexpr double BasePanSpeed = 0.8;        // alturas por segundo: no alto, a câmera anda mais rápido
	constexpr double BaseTurnSpeed = 60.0;      // graus/s com Q e E
	constexpr float BaseEdgeMargin = 10.0f;     // px: o cursor a essa distância da borda da tela move a câmera
	constexpr double BaseMinPitch = 5.0;        // graus abaixo do horizonte: a visão mais plana
	constexpr double BaseMaxPitch = 89.0;
	constexpr double BaseEyeClearance = 500.0;  // cm acima do chão sob o olho
	constexpr double BaseTraceSpan = 2000000.0; // cm: o raio vai de 10 km acima a 10 km abaixo do pátio
	constexpr double BaseSurveySpin = 9.0;      // graus/s de giro durante a medida de cada altura
	constexpr float BaseSurveyLoaded = 99.9f;   // % do Cesium que vale como terreno carregado
	// s parados em cada altura antes de medir: no quadro do salto de uma altura para outra, o motor vê um movimento
	// enorme, e o borrão de movimento e o TSR borram a imagem por alguns quadros.
	constexpr double BaseSurveyMinSettle = 2.0;
}

double FBaseCamera::DefaultPitch(double HeightMeters)
{
	// 35° a 30 m e 65° a 20 km, em escala logarítmica da altura.
	const double Fraction = FMath::Clamp(FMath::Loge(HeightMeters / BaseMinHeight) / FMath::Loge(BaseMaxHeight / BaseMinHeight), 0.0, 1.0);
	return FMath::Lerp(35.0, 65.0, Fraction);
}

double FBaseCamera::DefaultPitchForDistance(double DistanceMeters)
{
	const double Fraction = FMath::Clamp(FMath::Loge(DistanceMeters / BaseMinDistance) / FMath::Loge(BaseMaxDistance / BaseMinDistance), 0.0, 1.0);
	return FMath::Lerp(35.0, 65.0, Fraction);
}

double FBaseCamera::GetHeight() const
{
	return Distance * FMath::Sin(FMath::DegreesToRadians(Pitch));
}

void FBaseCamera::SetSurveyHeight(double HeightMeters)
{
	Pitch = DefaultPitch(HeightMeters);
	Distance = HeightMeters / FMath::Sin(FMath::DegreesToRadians(Pitch));
}

double FBaseCamera::GroundHeight(UWorld& World, const FVector2D& Point) const
{
	FHitResult Hit;
	const FVector Start(Point, 0.5 * BaseTraceSpan);
	const FVector End(Point, -0.5 * BaseTraceSpan);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BaseCameraGround), false);
	if (World.LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		return Hit.ImpactPoint.Z;
	}
	return 0.0;
}

void FBaseCamera::Look(float DeltaX, float DeltaY)
{
	// Arrastar para os lados gira a visão; para cima, a câmera sobe para olhar mais de cima (aérea); para baixo, desce
	// para mais perto do horizonte (plana). O eixo Y do mouse na Unreal é positivo para cima.
	const double Sensitivity = FMath::Max(0.0f, CVarBaseLookSensitivity.GetValueOnGameThread());
	Yaw = FMath::Fmod(Yaw - DeltaX * Sensitivity + 360.0, 360.0);
	if (DeltaY != 0.0f)
	{
		Pitch = FMath::Clamp(Pitch + DeltaY * Sensitivity, BaseMinPitch, BaseMaxPitch);
		bPitchSetByPlayer = true;
	}
}

void FBaseCamera::Zoom(int32 Steps)
{
	Distance = FMath::Clamp(Distance * FMath::Pow(BaseZoomStep, static_cast<double>(Steps)), BaseMinDistance, BaseMaxDistance);
}

void FBaseCamera::Update(UWorld& World, const APlayerController* Controller, float DeltaSeconds, FVector& OutEye, FRotator& OutRotation)
{
	if (IsSurveying())
	{
		UpdateSurvey(World, DeltaSeconds);
	}
	else if (Controller)
	{
		// W/S para a frente e para trás na direção em que a câmera olha, A/D para os lados, Q/E giram.
		const double YawRad = FMath::DegreesToRadians(Yaw);
		const FVector2D Forward(-FMath::Cos(YawRad), FMath::Sin(YawRad)); // do olho para o ponto, no plano
		const FVector2D Right(-Forward.Y, Forward.X);
		// A e D, as setas ← e →, e o cursor nas bordas da tela movem do mesmo jeito, como num RTS. As setas ↑ e ↓
		// continuam acelerando o tempo, como no resto do jogo.
		double Ahead = (Controller->IsInputKeyDown(EKeys::W) ? 1.0 : 0.0) - (Controller->IsInputKeyDown(EKeys::S) ? 1.0 : 0.0);
		double Side = (Controller->IsInputKeyDown(EKeys::D) || Controller->IsInputKeyDown(EKeys::Right) ? 1.0 : 0.0)
			- (Controller->IsInputKeyDown(EKeys::A) || Controller->IsInputKeyDown(EKeys::Left) ? 1.0 : 0.0);
		int32 ViewportX = 0, ViewportY = 0;
		float MouseX = 0.0f, MouseY = 0.0f;
		Controller->GetViewportSize(ViewportX, ViewportY);
		if (Controller->ShouldShowMouseCursor() && Controller->GetMousePosition(MouseX, MouseY) && ViewportX > 0 && ViewportY > 0)
		{
			Side += MouseX <= BaseEdgeMargin ? -1.0 : MouseX >= ViewportX - 1 - BaseEdgeMargin ? 1.0 : 0.0;
			Ahead += MouseY <= BaseEdgeMargin ? 1.0 : MouseY >= ViewportY - 1 - BaseEdgeMargin ? -1.0 : 0.0;
		}
		const FVector2D Move = Forward * FMath::Clamp(Ahead, -1.0, 1.0) + Right * FMath::Clamp(Side, -1.0, 1.0);
		Focus += Move.GetSafeNormal() * (BasePanSpeed * Distance * 100.0 * DeltaSeconds);
		const double Turn = (Controller->IsInputKeyDown(EKeys::E) ? 1.0 : 0.0) - (Controller->IsInputKeyDown(EKeys::Q) ? 1.0 : 0.0);
		Yaw = FMath::Fmod(Yaw + Turn * BaseTurnSpeed * DeltaSeconds + 360.0, 360.0);
	}
	if (!bPitchSetByPlayer && !IsSurveying())
	{
		Pitch = DefaultPitchForDistance(Distance);
	}

	// O olho fica atrás do ponto, na direção Yaw, subindo Pitch graus: a altura conta a partir do chão no ponto.
	const double Ground = GroundHeight(World, Focus);
	const FVector Target(Focus, Ground);
	const double PitchRad = FMath::DegreesToRadians(Pitch);
	const double YawRad = FMath::DegreesToRadians(Yaw);
	FVector Eye = Target + FVector(FMath::Cos(YawRad) * FMath::Cos(PitchRad), -FMath::Sin(YawRad) * FMath::Cos(PitchRad), FMath::Sin(PitchRad)) * (Distance * 100.0);
	// Um morro entre o ponto e o olho não engole a câmera: ela fica acima do chão sob ela.
	const double GroundUnderEye = GroundHeight(World, FVector2D(Eye));
	Eye.Z = FMath::Max(Eye.Z, GroundUnderEye + BaseEyeClearance);
	OutEye = Eye;
	OutRotation = FRotationMatrix::MakeFromX(Target - Eye).Rotator();
}

void FBaseCamera::StartSurvey(const TArray<double>& Heights, double SettleLimit, double MeasureTime, const FString& ScreenshotPrefix)
{
	SurveyHeights = Heights;
	SurveyIndex = 0;
	SurveySettleLimit = SettleLimit;
	SurveyMeasureTime = MeasureTime;
	SurveyShotPrefix = ScreenshotPrefix;
	bSurveyMeasuring = false;
	SurveyClock = 0.0;
	bPitchSetByPlayer = false;
	if (SurveyHeights.Num() > 0)
	{
		SetSurveyHeight(SurveyHeights[0]);
	}
}

FString FBaseCamera::SurveyPhase() const
{
	if (!IsSurveying())
	{
		return TEXT("base");
	}
	return FString::Printf(TEXT("base_%05.0fm%s"), SurveyHeights[SurveyIndex], bSurveyMeasuring ? TEXT("") : TEXT("_carregando"));
}

void FBaseCamera::UpdateSurvey(UWorld& World, float DeltaSeconds)
{
	SurveyClock += DeltaSeconds;
	const double Height = SurveyHeights[SurveyIndex];
	if (!bSurveyMeasuring)
	{
		// Espera o terreno carregar em volta da câmera, até um limite: a demora é uma das medidas.
		float Progress = 100.0f;
		for (TActorIterator<ACesium3DTileset> It(&World); It; ++It)
		{
			Progress = FMath::Min(Progress, It->GetLoadProgress());
		}
		if (Progress >= BaseSurveyLoaded && SurveyLoadedAt < 0.0)
		{
			SurveyLoadedAt = SurveyClock;
		}
		if ((Progress >= BaseSurveyLoaded && SurveyClock >= BaseSurveyMinSettle) || SurveyClock >= SurveySettleLimit)
		{
			if (SurveyLoadedAt >= 0.0)
			{
				UE_LOG(LogFlight, Display, TEXT("Base: %.0f m, terreno carregado em %.1f s"), Height, SurveyLoadedAt);
			}
			else
			{
				UE_LOG(LogFlight, Display, TEXT("Base: %.0f m, terreno AINDA CARREGANDO depois de %.1f s (%.1f%%)"), Height, SurveyClock, Progress);
			}
			SurveyLoadedAt = -1.0;
			bSurveyMeasuring = true;
			bSurveyShotTaken = false;
			SurveyClock = 0.0;
		}
		return;
	}

	// A captura sai parada, logo no começo da medida: girando, o borrão de movimento esconderia o detalhe do chão.
	// Depois, a medida gira devagar, para o terreno em volta entrar e sair do quadro como num RTS.
	if (bSurveyShotTaken || SurveyShotPrefix.IsEmpty())
	{
		Yaw = FMath::Fmod(Yaw + BaseSurveySpin * DeltaSeconds, 360.0);
	}
	if (!bSurveyShotTaken && !SurveyShotPrefix.IsEmpty())
	{
		const FString Filename = FPaths::ProjectSavedDir() / TEXT("Screenshots") / FString::Printf(TEXT("%s_Base_%05.0fm.png"), *SurveyShotPrefix, Height);
		FScreenshotRequest::RequestScreenshot(Filename, true, false);
		bSurveyShotTaken = true;
	}
	if (SurveyClock >= SurveyMeasureTime)
	{
		++SurveyIndex;
		bSurveyMeasuring = false;
		SurveyClock = 0.0;
		if (IsSurveying())
		{
			SetSurveyHeight(SurveyHeights[SurveyIndex]);
		}
	}
}
