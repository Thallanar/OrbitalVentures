#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Terrain/Heightfield.h"

#include "BaseTerrainActor.generated.h"

class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UTexture;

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

	/** Lê o relevo e monta a malha. FlatArea (m, eixos do mundo) fica plana na altura zero, como o pátio. */
	bool Build(const FString& HeightfieldPath, const FBox2D& FlatArea);

	/** A área coberta, em metros nos eixos do mundo: é o recorte do Cesium. */
	FBox2D GetArea() const;

	const Terrain::FHeightfield& GetHeightfield() const { return Field; }

	/**
	 * Passa o chão para o material M_BaseGround, com a foto de satélite da área (Area em metros, eixos do mundo). Sem o
	 * material, o chão fica com a cor provisória.
	 */
	void ApplyPhoto(UTexture* Photo, const FBox2D& Area);

private:
	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> Chunks;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> GroundMaterial;

	UPROPERTY()
	TObjectPtr<UTexture> PhotoTexture;

	Terrain::FHeightfield Field;
};
