#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaBeachHouse.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class USceneComponent;

enum class EHousePart : uint8
{
	House,
	Trim,
	Roof,
	Wood,
	Glass,
	Siding,
	None
};

/**
 * Beach house blockout in cut-paper style: stilted deck, hollow teal-siding
 * walls with a real door opening, white trim, a gable roof, a wood porch with
 * steps, and a few paper props inside so the player can walk through the room.
 * The front faces -Y. Colours come from the material instances created by
 * viceversa_step1.py; planks use the darker siding instance.
 * Flat paper: the range no longer adds outline hulls, only the offset shadow
 * slab under the house. No outlines keeps every face one flat colour.
 */
UCLASS()
class VICE_VERSA_API AViceVersaBeachHouse : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaBeachHouse();

	virtual void OnConstruction(const FTransform& Transform) override;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString HouseMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_House");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString SidingMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Siding");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString TrimMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Trim");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString RoofMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Roof");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString WoodMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Wood");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString GlassMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Sky");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString ShadowMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Shadow");

private:
	UPROPERTY()
	TObjectPtr<USceneComponent> Root;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Parts;

	UPROPERTY()
	TArray<uint8> PartKinds;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> ShadowSlab;

	UStaticMeshComponent* MakePart(const TCHAR* Name, UStaticMesh* Mesh, const FVector& Location,
		const FRotator& Rotation, const FVector& Scale, bool bCollision, EHousePart Kind);

	void ApplyMaterials();
};
