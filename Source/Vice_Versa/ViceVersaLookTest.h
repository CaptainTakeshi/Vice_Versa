#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaLookTest.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class USceneComponent;

/**
 * Step 1 look test. Builds one paper-cut box and one paper-cut palm tree with
 * hard offset shadow slabs and no outline hulls, so every face is flat paper.
 * All colours come from the material instances created by
 * Content/Python/viceversa_step1.py.
 */
UCLASS()
class VICE_VERSA_API AViceVersaLookTest : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaLookTest();

	virtual void OnConstruction(const FTransform& Transform) override;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString HouseMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_House");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString WoodMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Wood");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString LeafMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Leaf");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString ShadowMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Shadow");

private:
	UPROPERTY()
	TObjectPtr<USceneComponent> Root;

	UPROPERTY()
	TObjectPtr<USceneComponent> PalmRoot;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Box;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> PalmTrunk;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Fronds;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Shadows;

	UStaticMeshComponent* MakePart(USceneComponent* Parent, const TCHAR* Name, UStaticMesh* Mesh,
		const FVector& Location, const FRotator& Rotation, const FVector& Scale, bool bCollision);

	void ApplyMaterials();
};
