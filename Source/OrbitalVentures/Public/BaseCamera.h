#pragma once

#include "CoreMinimal.h"

class APlayerController;
class UWorld;

/**
 * A câmera de RTS sobre a base: olha um ponto no chão de cima, de 30 m a 20 km de altura. W, A, S e D movem o ponto,
 * Q e E giram, a roda aproxima e afasta, e arrastar com o botão do meio gira (para os lados) e inclina (para cima, mais
 * aérea; para baixo, mais plana). A altura é medida do chão de verdade, com
 * um raio contra o terreno do Cesium, e a câmera nunca entra no relevo.
 *
 * O percurso de medida (-BaseSurvey) desce por uma lista de alturas: em cada uma, espera o terreno do Cesium carregar
 * (e diz quanto demorou), mede alguns segundos girando devagar e pede uma captura. É o passo 2 do M2.5.
 */
class ORBITALVENTURES_API FBaseCamera
{
public:
	/** Move a câmera conforme as teclas e devolve o olho e a rotação dela. */
	void Update(UWorld& World, const APlayerController* Controller, float DeltaSeconds, FVector& OutEye, FRotator& OutRotation);

	/** Arrastar com o botão do meio: X gira, Y inclina (positivo, mais aérea). */
	void Look(float DeltaX, float DeltaY);

	/** A roda do mouse: positivo aproxima. */
	void Zoom(int32 Steps);

	/** O ponto no chão que a câmera olhou no último Update (cm, no mundo, com a altura do chão). */
	const FVector& GetViewTarget() const { return ViewTarget; }
	/** A distância do olho ao ponto olhado no último Update (m), já com a transição do modo mapa. */
	double GetViewDistance() const { return ViewDistanceMeters; }
	/** A altura do chão (cm, no Z do mundo) sob um ponto (cm), como a câmera a mede: o pátio da plataforma e a água contam. */
	double GroundHeight(UWorld& World, const FVector2D& Point) const;

	/** A altura do olho acima do chão no ponto olhado (m), que muda com a distância e a inclinação. */
	double GetHeight() const;

	/** Prende o ponto olhado ao retângulo Area (m) e o zoom a MaxDistanceMeters. Não vale para o percurso de medida. */
	void SetBounds(const FBox2D& Area, double MaxDistanceMeters);

	/**
	 * O pátio da plataforma (m, eixos do mundo): ali o terreno tem um furo, e o modelo da plataforma, que não tem
	 * colisão, faz o chão. Dentro do retângulo, a câmera toma o chão na altura do pátio, em vez de cair pelo furo.
	 */
	void SetPadArea(const FBox2D& Area, double DeckHeightCentimeters);

	/** O ponto no chão que a câmera olha, em metros nos eixos do mundo (X leste, Y sul), a partir da plataforma. */
	void SetFocus(const FVector2D& Meters) { Focus = Meters * 100.0; }

	/** Começa o percurso de medida. Cada altura (m) é uma fase do registro de desempenho. */
	void StartSurvey(const TArray<double>& Heights, double SettleLimit, double MeasureTime, const FString& ScreenshotPrefix);
	/** 0 na vista normal, 1 no modo mapa (a vista fixa do mapa inteiro, no zoom máximo), entre os dois na transição. */
	float GetMapBlend() const { return MapBlend; }

	/** Liga ou desliga o modo mapa sem a roda do mouse (para as capturas, com -BaseMapMode). */
	void SetMapMode(bool bEnabled) { bMapMode = bEnabled; }

	/** A direção de onde a câmera olha (graus a partir do leste, para o norte): 0 olha para oeste. */
	void SetYaw(double Degrees) { Yaw = Degrees; }

	/**
	 * Põe o olho a HeightMeters acima do ponto olhado, inclinado PitchDegrees abaixo do horizonte (zero: a inclinação
	 * típica da altura). Para as capturas e os vídeos fora do percurso (-BaseHeight).
	 */
	void SetView(double HeightMeters, double PitchDegrees);

	/** Fixa a inclinação do percurso (graus abaixo do horizonte); zero volta à típica de cada altura. */
	void SetSurveyPitch(double Degrees) { SurveyPitch = Degrees; }
	bool IsSurveying() const { return SurveyIndex >= 0 && SurveyIndex < SurveyHeights.Num(); }
	bool IsSurveyDone() const { return SurveyIndex >= SurveyHeights.Num() && SurveyHeights.Num() > 0; }

	/** A fase do percurso, como "base_2000m" ou "base_2000m_carregando"; sem percurso, "base". */
	FString SurveyPhase() const;

private:
	void UpdateSurvey(UWorld& World, float DeltaSeconds);
	/** A inclinação típica de uma câmera de RTS para a altura: mais deitada perto do chão, mais de cima no alto. */
	static double DefaultPitch(double HeightMeters);
	/** A mesma inclinação típica, a partir da distância ao ponto olhado, para o zoom do jogador. */
	static double DefaultPitchForDistance(double DistanceMeters);
	/** O percurso chega exatamente a esta altura, com a inclinação típica dela. */
	void SetSurveyHeight(double HeightMeters);

	FVector2D Focus = FVector2D::ZeroVector; // cm, o ponto no chão que a câmera olha
	FVector ViewTarget = FVector::ZeroVector;
	double ViewDistanceMeters = 420.0;
	// O zoom é a distância do olho ao ponto olhado: inclinar gira em volta do ponto sem mudar a distância, e só a roda
	// aproxima e afasta. A primeira versão guardava a altura, e inclinar para a visão plana afastava a câmera.
	double Distance = 420.0;                 // m do olho ao ponto olhado
	FBox2D PadArea = FBox2D(ForceInit);      // m; inválido = sem plataforma
	double PadDeckHeight = 0.0;              // cm
	FBox2D Bounds = FBox2D(ForceInit);       // m; inválido = sem limite
	FVector2D LastMouse = FVector2D::ZeroVector;
	bool bMouseSeen = false;
	bool bMouseMoved = false; // a rolagem pelas bordas só vale depois que o mouse se mexe
	bool bMapMode = false;
	float MapBlend = 0.0f;
	double MaxDistance = 0.0;                // m; zero = o máximo da câmera
	double Yaw = 225.0;                      // graus, a direção de onde a câmera olha, a partir do leste
	double Pitch = 45.0;                     // graus abaixo do horizonte
	bool bPitchSetByPlayer = false;

	TArray<double> SurveyHeights;
	int32 SurveyIndex = -1;
	bool bSurveyMeasuring = false;
	double SurveyClock = 0.0;     // s reais desde a chegada à altura, ou desde o começo da medida
	double SurveyLoadedAt = -1.0; // s desde a chegada em que o terreno ficou carregado; negativo enquanto não fica
	double SurveySettleLimit = 30.0;
	double SurveyMeasureTime = 10.0;
	bool bSurveyShotTaken = false;
	FString SurveyShotPrefix;
	double SurveyPitch = 0.0;
};
