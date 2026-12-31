import { api } from "@/lib/api"

type Consumables = {
    name: string,
    code: string,
    nutriments?: NutrimentType[]
}
type DietProp = {
    name: string,
    consumables?: Consumables[]
}

type NutrimentType = {
    value_100g: null | number,
    name: string,
    prepared_100g: null | number,
    prepared_serving: null | number,
    prepared_unit:null | number,
    prepared_value:null | number,
    serving: number,
    unit: string,
    value: number
}
type ProductName = {
    lang: string,
    text: string
}
type ExternalConsumable = {
    dataAmount?: number,
    code: string,
    ingredients: string,
    ingredients_text: {
        lang: string,
        text: string,
    }[]
    nutriments: NutrimentType[],
    product: string
}

type ExternalConsumables = {
    consumables: ExternalConsumable[]
}
type nutrientsRequest = {
    additionalProp1: number,
    additionalProp2: number,
    additionalProp3: number
}
type ConsumableRequest = {
    name: string,
    code: string,
    nutriments: NutrimentType[],
    weight: number,
    quantity: number,
    allergies: string[]
}
type CreateTableRequestType = {
    name: string,
    consumables: ConsumableRequest[]
}
const getDietPlan = async () => {
    let dietPlan = await api.get("/api/v1/plans/userplans");
    return dietPlan.data;
}

const getExternalConsumables = async () => {
    const externalConsumables = await api.get("/api/v1/consumables/sciencedata");
    return externalConsumables.data;
}

export type {
    Consumables,
    DietProp,
    ExternalConsumable,
    ExternalConsumables,
    ConsumableRequest,
    CreateTableRequestType,
    NutrimentType
}

export {
    getDietPlan,
    getExternalConsumables
}
