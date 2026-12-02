package com.neoterra.trade.mixin;

import com.minecolonies.core.datalistener.model.Disease;
import com.minecolonies.core.entity.citizen.citizenhandlers.CitizenDiseaseHandler;
import com.neoterra.trade.NeoterraConfig;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** No sickness: citizens never catch a disease, and anyone already sick (older worlds) is cured. Config citizens.noSickness. */
@Mixin(value = CitizenDiseaseHandler.class, remap = false)
public abstract class CitizenDiseaseMixin
{
    @Shadow public abstract boolean isSick();

    @Shadow public abstract void cure();

    @Inject(method = "setDisease", at = @At("HEAD"), cancellable = true)
    private void neoterra$noDisease(final Disease disease, final CallbackInfoReturnable<Boolean> cir)
    {
        if (NeoterraConfig.noSickness() && disease != null)
        {
            cir.setReturnValue(false);
        }
    }

    @Inject(method = "canBecomeSick", at = @At("HEAD"), cancellable = true)
    private void neoterra$neverSick(final CallbackInfoReturnable<Boolean> cir)
    {
        if (NeoterraConfig.noSickness())
        {
            cir.setReturnValue(false);
        }
    }

    @Inject(method = "update", at = @At("HEAD"), cancellable = true)
    private void neoterra$cureExisting(final int tickRate, final CallbackInfo ci)
    {
        if (NeoterraConfig.noSickness())
        {
            if (isSick())
            {
                cure();
            }
            ci.cancel();
        }
    }
}
