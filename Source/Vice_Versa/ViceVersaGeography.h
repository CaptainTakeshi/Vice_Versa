#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaGeography.generated.h"

class UMaterialInterface;
struct FPaperFloridaStream;

/** Local map detail over the World Partition coastline. Only the catalogue is statewide. */
UCLASS()
class VICE_VERSA_API AViceVersaGeography : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaGeography();
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	UPROPERTY(EditAnywhere, Category="Vice Versa|Geography")
	TObjectPtr<UMaterialInterface> PaperMaterial;

	/** Pump the same bounded queue in the editor, including when realtime is off. */
	UFUNCTION(BlueprintCallable, Category="Vice Versa|Geography")
	void PreviewAt(FVector Location);

private:
	void StreamAt(const FVector& Focus, APawn* Player);
	TSharedPtr<FPaperFloridaStream, ESPMode::ThreadSafe> Stream;
};
