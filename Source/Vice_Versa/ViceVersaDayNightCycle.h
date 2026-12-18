#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaDayNightCycle.generated.h"

class UMaterialParameterCollection;
class UStaticMeshComponent;
class USceneComponent;
class APawn;

/**
 * One point on the 24 hour colour loop. All colours are display referred,
 * 0 to 1, because M_VV_NeutralTone replaces the tonemapper and the paper
 * material writes them straight to the back buffer.
 */
USTRUCT(BlueprintType)
struct FVVTimeKey
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	float Hour = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	FLinearColor SkyTop = FLinearColor(0.07f, 0.04f, 0.18f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	FLinearColor SkyBottom = FLinearColor(0.66f, 0.06f, 0.55f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	FLinearColor Sun = FLinearColor(1.0f, 0.79f, 0.22f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	FLinearColor SunBand = FLinearColor(0.97f, 0.57f, 0.16f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	FLinearColor Tint = FLinearColor::White;
};

/**
 * Day and night loop for the paper beach set. It writes five colours into the
 * MPC_ViceVersa parameter collection, which M_VV_PaperFibre, M_VV_SkyGradient,
 * M_VV_SunDisc and M_VV_SunBand read. Nothing is lit, so the loop is a palette
 * change plus the flat sun disc on its arc - no lights, no dynamic materials.
 * The default hour is 18.6, the sunset of the reference image.
 */
UCLASS()
class VICE_VERSA_API AViceVersaDayNightCycle : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaDayNightCycle();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Jump the loop to an hour of the day, 0 to 24. */
	UFUNCTION(BlueprintCallable, Category = "Vice Versa")
	void SetTimeOfDay(float Hour);

	UFUNCTION(BlueprintPure, Category = "Vice Versa")
	float GetTimeOfDay() const { return TimeOfDay; }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	float TimeOfDay = 18.6f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	bool bAnimate = true;

	/** Seconds for one full 24 hour loop. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	float CycleSeconds = 240.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vice Versa")
	TArray<FVVTimeKey> Keys;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString CollectionPath = TEXT("/Game/ViceVersa/Materials/MPC_ViceVersa");

private:
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> SunPivot;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> SunDisc;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TArray<TObjectPtr<UStaticMeshComponent>> SunBands;

	UPROPERTY()
	TObjectPtr<UMaterialParameterCollection> Collection;

	float RefreshAccumulator = 0.0f;

	bool bSkyFollowReady = false;

	void EnsureKeys();
	FVVTimeKey SampleKey(float Hour) const;
	void ApplyTimeOfDay(float Hour);
	void WriteCollection(const FVVTimeKey& Key);
	void PlaceSun(float Hour);
	void UpdateSkyFollow();
};
