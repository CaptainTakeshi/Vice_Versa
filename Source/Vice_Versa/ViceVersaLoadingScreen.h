#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ViceVersaLoadingScreen.generated.h"

class UBorder;
class UCanvasPanel;
class UImage;
class UProgressBar;
class UTextBlock;

DECLARE_DELEGATE(FViceVersaLoadingFinished);

/**
 * Full-screen paper loading card. All motion is timed here in C++, so the
 * screen needs no UMG animation asset and no Blueprint graph. The layout and
 * the art come from /Game/ViceVersa/UI/WBP_LoadingScreen.
 */
UCLASS()
class VICE_VERSA_API UViceVersaLoadingScreen : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Fill the card and start the paper clock. */
	void BeginLoading(const FText& InChapter, const FText& InTitle);

	/** The map is up: fill the bar, hold, fade out, then report OnFinished. */
	void FinishLoading();

	/** Leave at once, for a load that failed or took too long. */
	void AbortLoading();

	/** The subsystem removes the screen when this fires. */
	FViceVersaLoadingFinished OnFinished;

	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UCanvasPanel> ArtLayer;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> SlideA;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> SlideB;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> Wipe;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> Plate1;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> Plate2;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> Plate3;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UImage> Plate4;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UBorder> HeaderCard;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UBorder> Footer;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> ChapterLabel;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> TitleLabel;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> PercentLabel;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UProgressBar> LoadBar;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UBorder> HintCard;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> HintTitle;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> HintBody;

	TArray<TObjectPtr<UImage>> Plates;

	double StartSeconds = 0.0;
	double ReadySeconds = -1.0;
	double AbortSeconds = -1.0;
	double HintFadeSeconds = 0.0;
	double NextHintSeconds = 0.0;
	double NextSlideSeconds = 0.0;
	double WipeStart = -1.0;
	double BoilSeconds = 0.0;
	double SlideStartSeconds = 0.0;
	int32 PlateIndex = 0;
	int32 HintIndex = -1;
	int32 ShownPercent = -1;
	float WipeSpan = 1920.0f;
	bool bPrepared = false;
	bool bFinished = false;

	void ShowHint();
	void FinishNow();
};
