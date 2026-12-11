#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Terrain/Heightfield.h"
#include "Terrain/Shoreline.h"

#include "BaseTerrainActor.generated.h"

class AExponentialHeightFog;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UTexture;
class UTexture2D;

/**
 * O chão próprio da base (M2.5, passo 4b): o relevo amostrado do Cesium (4a), preparado e desenhado em blocos de
 * 250 m, com colisão. O preparo e a malha são C++ puro (Terrain::, no BaseBuilding); este ator só os entrega ao motor.
 *
 * O relevo é suavizado (o Cesium aqui tem uns 30 m de resolução, e os triângulos dele apareciam), ganha relevo fino e
 * fica plano sob o pátio da plataforma. A borda não muda, para encostar no Cesium em volta, que é recortado na área.
 */
UCLASS()
class ORBITALVENTURES_API ABaseTerrainActor : public AActor
{
	GENERATED_BODY()

public:
	ABaseTerrainActor();

	virtual void Tick(float DeltaSeconds) override;

	/** Lê o relevo e monta a malha. FlatArea (m, eixos do mundo) fica plana na altura zero, como o pátio. */
	bool Build(const FString& HeightfieldPath, const FBox2D& FlatArea);

	/** A área coberta, em metros nos eixos do mundo: é o recorte do Cesium. */
	FBox2D GetArea() const;

	const Terrain::FHeightfield& GetHeightfield() const { return Field; }

	/**
	 * Passa o chão para o material M_BaseGround, com a foto de satélite da área (Area em metros, eixos do mundo). Sem o
	 * material, o chão fica com a cor provisória.
	 */
	void ApplyPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area);

	/**
	 * O entorno da vista da base (M2.5, passo 4c2): o relevo real em volta do mapa (HeightfieldPath, 20 × 20 km), o mar
	 * até o horizonte e uma névoa leve de distância. Montado escondido; SetHorizonVisible o mostra.
	 */
	void BuildSurroundings(const FString& HeightfieldPath);

	/** O material do entorno, com a foto de satélite da área maior (Area, em metros). */
	void ApplySurroundingsPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area);

	/** A área do entorno, em metros; inválida sem o entorno. */
	FBox2D GetSurroundingsArea() const;

	/** Mostra o horizonte (na vista da base, sem o Cesium) ou o esconde (no voo, com o Cesium). */
	void SetHorizonVisible(bool bVisible);

	/**
	 * Escurece tudo fora do mapa (o entorno e o mar), de 0 (normal) a 1 (o modo mapa da câmera da base), e tira a névoa
	 * de distância, que encobriria o mapa visto de longe.
	 */
	void SetOutsideDim(float Amount);

	/** A altura do mar, em metros: a parte mais baixa e plana do relevo amostrado. */
	double GetSeaLevel() const { return SeaLevel; }

private:
	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> Chunks;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> GroundMaterial;

	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> HorizonChunks;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SurroundingsMaterial;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SeaMaterial;

	float OutsideDim = 0.0f;

	UPROPERTY()
	TObjectPtr<UTexture> SurroundingsPhoto;

	UPROPERTY()
	TObjectPtr<UTexture> SurroundingsClasses;

	Terrain::FHeightfield Surroundings;

	UPROPERTY()
	TObjectPtr<UProceduralMeshComponent> Sea;

	UPROPERTY()
	TObjectPtr<AExponentialHeightFog> Fog;

	/**
	 * A distância à costa (m, positiva no mar) que Terrain::ShapeCoast usou no mapa e no entorno, juntadas numa textura
	 * (ShoreTexture) que o mar e o chão leem: o mar se recorta onde ela é negativa, e o chão pinta a areia molhada.
	 */
	Terrain::FHeightfield MapShore;
	Terrain::FHeightfield SurroundingsShore;
	FVector2D ShoreMin = FVector2D::ZeroVector; // cm
	double ShoreSize = 0.0;                     // cm
	int32 ShoreCells = 0;

	/** Passa a textura da costa a um material (o mar, o chão do mapa ou o do entorno), se as duas existem. */
	void SetShoreParameters(UMaterialInstanceDynamic* Material) const;

	UPROPERTY()
	TObjectPtr<UTexture2D> ShoreTexture;

	/** O Sol da cena, para o brilho dele na água. */
	TWeakObjectPtr<AActor> SunLight;

	/** O relógio das ondas, em segundos de jogo: anda com a aceleração do tempo, como a fumaça. */
	double SeaTime = 0.0;

	void ApplyShore(const Terrain::FShoreDistance& Shore);

	double SeaLevel = 0.0;

	UPROPERTY()
	TObjectPtr<UTexture> PhotoTexture;

	UPROPERTY()
	TObjectPtr<UTexture> ClassTexture;

	Terrain::FHeightfield Field;
};
